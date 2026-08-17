Ext.ns("SYNO.SDS.Acmesh");

SYNO.SDS.Acmesh.Application = Ext.extend(SYNO.SDS.AppInstance, {
    appWindowName: "SYNO.SDS.Acmesh.AppWindow"
});

SYNO.SDS.Acmesh.AppWindow = Ext.extend(SYNO.SDS.AppWindow, {
    CGI: "/webman/3rdparty/acmesh/webapi/config.cgi",

    constructor: function (cfg) {
        var me = this;
        me.providerSelect = me.makeSelect("acmesh-provider", "服务商", [
            ["dns_freedns", "FreeDNS"],
            ["dns_duckdns", "DuckDNS"],
            ["dns_cf", "Cloudflare"],
            ["dns_tencent", "腾讯云 DNS"],
            ["dns_dp", "DNSPod"],
            ["dns_ali", "Aliyun"],
            ["dns_he", "Hurricane Electric"],
            ["dns_gd", "GoDaddy"],
            ["dns_vultr", "Vultr"]
        ], "dns_freedns");
        me.userField = new Ext.form.TextField({ fieldLabel: "用户名", width: 260 });
        me.passField = new Ext.form.TextField({
            fieldLabel: "密码",
            inputType: "password",
            width: 260,
            emptyText: "不改则留空"
        });
        me.intervalSelect = me.makeSelect("acmesh-interval", "续期周期", [
            ["1296000", "每半个月"],
            ["2592000", "每一个月"],
            ["7776000", "每三个月"]
        ], "2592000");
        me.domainField = new Ext.form.TextField({
            fieldLabel: "证书域名",
            width: 260,
            emptyText: "example.com（同时签 *.example.com）"
        });
        me.issuedField = new Ext.form.DisplayField({
            fieldLabel: "已签发",
            value: "加载中…",
            htmlEncode: false
        });
        me.msgField = new Ext.form.DisplayField({
            hideLabel: true,
            value: "",
            htmlEncode: false
        });

        cfg = Ext.apply({
            title: "acme.sh",
            width: 640,
            height: 500,
            minWidth: 560,
            minHeight: 400,
            resizable: true,
            maximizable: true,
            minimizable: true,
            layout: "fit",
            items: [{
                xtype: "form",
                border: false,
                autoScroll: false,
                labelWidth: 80,
                bodyStyle: "padding:14px 16px 8px;overflow:visible",
                items: [
                    me.providerSelect,
                    me.userField,
                    me.passField,
                    me.intervalSelect,
                    me.domainField,
                    me.issuedField,
                    me.msgField
                ]
            }],
            buttons: [
                { text: "保存", handler: function () { me.saveAll(); } },
                { text: "签发域名", handler: function () { me.issueDomain(); } },
                { text: "下载证书", handler: function () { me.downloadCert(); } },
                { text: "查看日志", handler: function () { me.showLog(); } },
                { text: "刷新", handler: function () { me.loadConfig(); } }
            ]
        }, cfg || {});
        SYNO.SDS.Acmesh.AppWindow.superclass.constructor.call(this, cfg);
        me.loadConfig.defer(50, me);
    },

    makeSelect: function (id, label, options, def) {
        return new Ext.BoxComponent({
            fieldLabel: label,
            autoEl: {
                tag: "select",
                id: id,
                style: "width:260px;height:24px"
            },
            listeners: {
                afterrender: function (c) {
                    var s = c.el.dom;
                    var i;
                    for (i = 0; i < options.length; i++) {
                        s.options.add(new Option(options[i][1], options[i][0]));
                    }
                    s.value = def;
                }
            }
        });
    },

    sel: function (id) {
        var el = Ext.get(id);
        return el ? el.dom : null;
    },

    esc: function (s) {
        return Ext.util.Format.htmlEncode(s || "");
    },

    currentDomain: function () {
        return Ext.util.Format.trim(this.domainField.getValue() || "");
    },

    setMsg: function (text, ok) {
        var color = ok ? "#2e7d32" : "#c62828";
        this.msgField.setValue(text
            ? '<span style="color:' + color + ';">' + this.esc(text) + "</span>"
            : "");
    },

    callApi: function (method, extra, cb) {
        var me = this;
        var p = Ext.apply({ method: method }, extra || {});
        if (SYNO.SDS.Session && SYNO.SDS.Session.SynoToken) {
            p.SynoToken = SYNO.SDS.Session.SynoToken;
        }
        if (me.setStatusBusy) {
            me.setStatusBusy();
        }
        Ext.Ajax.request({
            url: me.CGI,
            method: method === "get" ? "GET" : "POST",
            params: p,
            scope: me,
            success: function (resp) {
                if (me.clearStatusBusy) {
                    me.clearStatusBusy();
                }
                var body;
                try {
                    body = Ext.decode(resp.responseText);
                } catch (e) {
                    cb.call(me, false, null, "返回内容无法解析");
                    return;
                }
                if (!body || !body.success) {
                    var msg = (body && body.error && body.error.msg) || "操作失败";
                    cb.call(me, false, body, msg);
                    return;
                }
                cb.call(me, true, body.data || {}, "");
            },
            failure: function () {
                if (me.clearStatusBusy) {
                    me.clearStatusBusy();
                }
                cb.call(me, false, null, "无法连接配置接口");
            }
        });
    },

    loadConfig: function () {
        var me = this;
        me.callApi("get", {}, function (ok, d, msg) {
            if (!ok) {
                me.setMsg(msg, false);
                return;
            }
            if (!me.sel("acmesh-provider")) {
                me.loadConfig.defer(100, me);
                return;
            }
            if (d.provider && me.sel("acmesh-provider")) {
                me.sel("acmesh-provider").value = d.provider;
            }
            me.userField.setValue(d.user || "");
            me.passField.setValue("");
            if (d.cron_seconds && me.sel("acmesh-interval")) {
                me.sel("acmesh-interval").value = String(d.cron_seconds);
            }
            me.renderDomains(d.domains || []);
            me.setMsg("", true);
        });
    },

    renderDomains: function (rows) {
        if (!rows.length) {
            this.issuedField.setValue("无");
            return;
        }
        var html = [];
        for (var i = 0; i < rows.length; i++) {
            var r = rows[i];
            html.push(this.esc(r.domain) + (r.renew ? "（下次续期 " + this.esc(r.renew) + "）" : ""));
        }
        this.issuedField.setValue(html.join("<br>"));
        if (!this.currentDomain()) {
            this.domainField.setValue(rows[0].domain);
        }
    },

    saveAll: function () {
        var me = this;
        me.callApi("set_ddns", {
            provider: (me.sel("acmesh-provider") && me.sel("acmesh-provider").value) || "",
            user: me.userField.getValue() || "",
            password: me.passField.getValue() || ""
        }, function (ok, d, msg) {
            if (!ok) {
                me.setMsg(msg, false);
                return;
            }
            me.callApi("set_cron", {
                interval: (me.sel("acmesh-interval") && me.sel("acmesh-interval").value) || 2592000
            }, function (ok2, d2, msg2) {
                me.setMsg(ok2 ? "已保存" : msg2, ok2);
                if (ok2) {
                    me.passField.setValue("");
                }
            });
        });
    },

    issueDomain: function () {
        var me = this;
        var domain = me.currentDomain();
        if (!domain) {
            me.setMsg("请填写证书域名", false);
            return;
        }
        me.callApi("issue", { domain: domain }, function (ok, d, msg) {
            if (!ok) {
                me.setMsg(msg, false);
                return;
            }
            me.setMsg("正在签发，请稍候…", true);
            me.waitIssue(domain, 0);
        });
    },

    waitIssue: function (domain, n) {
        var me = this;
        var apex = String(domain || "").replace(/^\*\./, "");
        if (n > 40) {
            me.setMsg("签发超时，请查看日志", false);
            me.loadConfig();
            return;
        }
        me.callApi("get", {}, function (ok, d) {
            var rows = (ok && d && d.domains) || [];
            var found = false;
            var i;
            for (i = 0; i < rows.length; i++) {
                if (rows[i].domain === apex || rows[i].domain === domain) {
                    found = true;
                    break;
                }
            }
            if (found) {
                me.callApi("deploy", { domain: apex }, function (ok2, d2, msg2) {
                    me.setMsg(ok2 ? (d2.message || "已签发并写入 DSM") : ("已签发，写入 DSM 失败：" + msg2), ok2);
                    me.loadConfig();
                });
                return;
            }
            me.waitIssue.defer(3000, me, [domain, n + 1]);
        });
    },

    downloadCert: function () {
        var me = this;
        var domain = me.currentDomain();
        if (!domain) {
            me.setMsg("请填写或选择要下载的证书域名", false);
            return;
        }
        me.callApi("download", { domain: domain }, function (ok, d, msg) {
            if (!ok) {
                me.setMsg(msg, false);
                return;
            }
            try {
                var raw = atob(d.b64 || "");
                var bytes = new Uint8Array(raw.length);
                for (var i = 0; i < raw.length; i++) {
                    bytes[i] = raw.charCodeAt(i);
                }
                var url = URL.createObjectURL(new Blob([bytes], { type: "application/gzip" }));
                var a = document.createElement("a");
                a.href = url;
                a.download = d.filename || "certs.tgz";
                document.body.appendChild(a);
                a.click();
                document.body.removeChild(a);
                URL.revokeObjectURL(url);
                me.setMsg("已开始下载", true);
            } catch (e) {
                me.setMsg("浏览器无法保存文件", false);
            }
        });
    },

    showLog: function () {
        var me = this;
        me.callApi("log", {}, function (ok, d, msg) {
            if (!ok) {
                me.setMsg(msg, false);
                return;
            }
            var ta = new Ext.form.TextArea({
                value: d.text || "(空)",
                readOnly: true,
                style: "font-family:monospace;font-size:12px;"
            });
            var win = new Ext.Window({
                title: "acme.sh 日志（末尾）",
                width: 680,
                height: 440,
                modal: true,
                layout: "fit",
                items: [ta],
                buttons: [
                    {
                        text: "刷新",
                        handler: function () {
                            me.callApi("log", {}, function (ok2, d2, msg2) {
                                if (ok2) {
                                    ta.setValue(d2.text || "(空)");
                                } else {
                                    me.setMsg(msg2, false);
                                }
                            });
                        }
                    },
                    { text: "关闭", handler: function () { win.close(); } }
                ]
            });
            win.show();
        });
    }
});
