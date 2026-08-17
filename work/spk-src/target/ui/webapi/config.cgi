#!/usr/bin/env python3
"""DSM 原生配置页 CGI：get / set_ddns / set_cron / issue / download"""
import base64
import json
import os
import re
import subprocess
import sys
from urllib.parse import parse_qs, unquote_plus

ENV_PATH = "/var/packages/acmesh/var/acme.env"
CERT_ROOT = "/var/packages/acmesh/var"
READ_SCRIPT = "/var/packages/acmesh/target/bin/acmesh-read-env"
WRITE_SCRIPT = "/var/packages/acmesh/target/bin/acmesh-write-env"
CTL_SCRIPT = "/var/packages/acmesh/target/bin/acmesh-ctl"
AUTH_CGI = "/usr/syno/synoman/webman/modules/authenticate.cgi"

PROVIDERS = {
    "dns_freedns": {"name": "FreeDNS", "user_key": "FREEDNS_User", "pass_key": "FREEDNS_Password"},
    "dns_duckdns": {"name": "DuckDNS", "user_key": "", "pass_key": "DuckDNS_Token"},
    "dns_cf": {"name": "Cloudflare", "user_key": "CF_Email", "pass_key": "CF_Key"},
    "dns_tencent": {"name": "腾讯云 DNS", "user_key": "Tencent_SecretId", "pass_key": "Tencent_SecretKey"},
    "dns_dp": {"name": "DNSPod", "user_key": "DP_Id", "pass_key": "DP_Key"},
    "dns_ali": {"name": "Aliyun", "user_key": "Ali_Key", "pass_key": "Ali_Secret"},
    "dns_he": {"name": "Hurricane Electric", "user_key": "HE_Username", "pass_key": "HE_Password"},
    "dns_gd": {"name": "GoDaddy", "user_key": "GD_Key", "pass_key": "GD_Secret"},
    "dns_vultr": {"name": "Vultr", "user_key": "", "pass_key": "VULTR_API_KEY"},
}

PROBE = [
    ("dns_freedns", "FREEDNS_User"),
    ("dns_duckdns", "DuckDNS_Token"),
    ("dns_cf", "CF_Email"),
    ("dns_tencent", "Tencent_SecretId"),
    ("dns_dp", "DP_Id"),
    ("dns_ali", "Ali_Key"),
    ("dns_he", "HE_Username"),
    ("dns_gd", "GD_Key"),
    ("dns_vultr", "VULTR_API_KEY"),
]

CRON_LABELS = {
    1296000: "每半个月",
    2592000: "每一个月",
    7776000: "每三个月",
}
DOMAIN_RE = re.compile(r"^(?:\*\.)?(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,}$")


def respond(ok, data=None, msg=""):
    sys.stdout.write("Content-Type: application/json\r\n")
    sys.stdout.write("Cache-Control: no-store\r\n\r\n")
    body = {"success": ok}
    if ok:
        body["data"] = data or {}
    else:
        body["error"] = {"msg": msg}
    json.dump(body, sys.stdout, ensure_ascii=False)
    sys.stdout.write("\n")


def authenticate():
    if not os.path.isfile(AUTH_CGI):
        return ""
    try:
        r = subprocess.run([AUTH_CGI], capture_output=True, text=True, timeout=5, env=os.environ.copy())
        return (r.stdout or "").strip()
    except Exception:
        return ""


def params():
    raw = os.environ.get("QUERY_STRING", "")
    if os.environ.get("REQUEST_METHOD", "GET").upper() == "POST":
        try:
            n = int(os.environ.get("CONTENT_LENGTH") or "0")
        except ValueError:
            n = 0
        if n > 0:
            raw = sys.stdin.read(n)
        elif not raw:
            raw = sys.stdin.read()
    parsed = parse_qs(raw, keep_blank_values=True)
    return {k: unquote_plus(v[0]) for k, v in parsed.items()}


def unquote(v):
    v = v.strip()
    if len(v) >= 2 and v[0] == "'" and v[-1] == "'":
        return v[1:-1].replace("'\\''", "'")
    if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
        return v[1:-1]
    return v


def parse_env(text):
    vars_ = {}
    for line in text.splitlines():
        m = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$", line)
        if m:
            vars_[m.group(1)] = unquote(m.group(2))
    return vars_


def sudo_run(args, stdin_text=None, timeout=15):
    cmd = ["/bin/sudo", "-n"] + args
    try:
        r = subprocess.run(
            cmd,
            input=stdin_text,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return r.returncode, r.stdout or "", r.stderr or ""
    except Exception as e:
        return 1, "", str(e)


def sudo_run_bin(args, timeout=15):
    try:
        r = subprocess.run(["/bin/sudo", "-n"] + args, capture_output=True, timeout=timeout)
        err = (r.stderr or b"").decode("utf-8", "replace")
        return r.returncode, r.stdout or b"", err
    except Exception as e:
        return 1, b"", str(e)


def needs_sudo(err):
    e = (err or "").lower()
    return "password is required" in e or "a terminal is required" in e or "you must have a tty" in e


def run_ctl(args, timeout=15):
    cmd = [CTL_SCRIPT] + list(args)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        code, out, err = r.returncode, r.stdout or "", r.stderr or ""
    except Exception as e:
        code, out, err = 1, "", str(e)
    if code == 0 or code in (2, 3, 4):
        return code, out, err
    if args and args[0] == "issue":
        return code, out, err
    sc, so, se = sudo_run(cmd, timeout=timeout)
    if sc == 0 or needs_sudo(err) or "password" in (err or "").lower():
        return sc, so, se
    return code, out, err


def run_ctl_bin(args, timeout=15):
    cmd = [CTL_SCRIPT] + list(args)
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout)
        code, out, err = r.returncode, r.stdout or b"", (r.stderr or b"").decode("utf-8", "replace")
    except Exception as e:
        code, out, err = 1, b"", str(e)
    if code == 0 or code in (2, 3, 4):
        return code, out, err
    sc, so, se = sudo_run_bin(cmd, timeout=timeout)
    if sc == 0 or needs_sudo(err) or "password" in (err or "").lower():
        return sc, so, se
    return code, out, err


def read_env_text():
    try:
        with open(ENV_PATH, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        pass
    code, out, _ = sudo_run([READ_SCRIPT])
    return out if code == 0 else ""


def write_env_text(text):
    if text and not text.endswith("\n"):
        text += "\n"
    tmp = ENV_PATH + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(tmp, 0o660)
        os.replace(tmp, ENV_PATH)
        return True, ""
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
    scripts = [WRITE_SCRIPT]
    real = os.path.realpath(WRITE_SCRIPT)
    if real not in scripts:
        scripts.append(real)
    last = ""
    for script in scripts:
        code, _, err = sudo_run([script], stdin_text=text)
        if code == 0:
            return True, ""
        last = (err or "").strip()
    return False, last[:160]


def set_env_key(text, key, value):
    lines = []
    found = False
    for line in text.splitlines():
        if re.match(r"^\s*" + re.escape(key) + r"\s*=", line):
            lines.append("%s=%s" % (key, value))
            found = True
        else:
            lines.append(line)
    if not found:
        lines.append("%s=%s" % (key, value))
    return "\n".join(lines) + "\n"


def detect_provider(vars_):
    key = vars_.get("ACME_DDNS_PROVIDER", "")
    if key in PROVIDERS:
        return key
    for p, k in PROBE:
        if vars_.get(k):
            return p
    return ""


def cron_info(vars_):
    try:
        sec = int(vars_.get("ACME_CRON_INTERVAL_SECONDS", "2592000") or "2592000")
    except ValueError:
        sec = 2592000
    if sec not in CRON_LABELS:
        sec = 2592000
    return CRON_LABELS[sec], sec


def list_domains():
    code, out, _ = run_ctl(["list"])
    if code != 0:
        return []
    rows = []
    for line in out.splitlines():
        if not line or line.startswith("Main_Domain"):
            continue
        parts = line.split("|")
        if not parts or not parts[0].strip():
            continue
        rows.append({
            "domain": parts[0].strip(),
            "san": parts[2].strip() if len(parts) > 2 else "",
            "created": parts[5].strip() if len(parts) > 5 else "",
            "renew": parts[6].strip() if len(parts) > 6 else "",
        })
    return rows


def daemon_running():
    pid_path = "/var/packages/acmesh/var/acme-daemon.pid"
    if not os.path.isfile(pid_path):
        return False
    try:
        pid = int(open(pid_path).read().strip())
        os.kill(pid, 0)
        return True
    except (OSError, ValueError):
        return False


def do_get():
    text = read_env_text()
    vars_ = parse_env(text)
    provider = detect_provider(vars_)
    info = PROVIDERS.get(provider, {})
    user_key = info.get("user_key", "")
    cron_text, cron_sec = cron_info(vars_)
    respond(True, {
        "login": authenticate() or "",
        "provider": provider,
        "provider_name": info.get("name", "（未配置）") if provider else "（未配置）",
        "user": vars_.get(user_key, "") if user_key else "",
        "password_set": bool(info.get("pass_key") and vars_.get(info.get("pass_key", ""), "")),
        "providers": [{"value": k, "label": v["name"]} for k, v in PROVIDERS.items()],
        "cron_seconds": cron_sec,
        "cron_label": cron_text,
        "cron_options": [{"value": k, "label": v} for k, v in CRON_LABELS.items()],
        "daemon_running": daemon_running(),
        "domains": list_domains(),
    })


def shell_quote(v):
    return "'" + v.replace("'", "'\\''") + "'"


def strip_ddns_keys(text):
    drop = set(["ACME_DDNS_PROVIDER"])
    for info in PROVIDERS.values():
        if info["user_key"]:
            drop.add(info["user_key"])
        if info["pass_key"]:
            drop.add(info["pass_key"])
    out = []
    for line in text.splitlines():
        m = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=", line)
        if m and m.group(1) in drop:
            continue
        if line.startswith("# ---- DDNS credentials"):
            continue
        out.append(line)
    while out and out[-1] == "":
        out.pop()
    return "\n".join(out)


def do_set_ddns(p):
    provider = (p.get("provider") or "").strip()
    user = (p.get("user") or "").strip()
    password = p.get("password") or ""
    if provider not in PROVIDERS:
        respond(False, msg="无效的服务商")
        return
    info = PROVIDERS[provider]
    text = read_env_text()
    vars_ = parse_env(text)
    old_provider = detect_provider(vars_)
    old_pass_key = PROVIDERS.get(old_provider, {}).get("pass_key", "") if old_provider else ""
    old_pass = vars_.get(old_pass_key, "") if old_pass_key else ""
    if not password:
        if old_provider == provider:
            password = old_pass
        else:
            respond(False, msg="切换服务商时必须填写密码")
            return
    if info["user_key"] and not user:
        respond(False, msg="请填写用户名")
        return
    if info["pass_key"] and not password:
        respond(False, msg="请填写密码")
        return
    body = strip_ddns_keys(text)
    lines = [body.rstrip(), "", "# ---- DDNS credentials (provider=%s) ----" % provider]
    if info["user_key"] and user:
        lines.append("%s=%s" % (info["user_key"], shell_quote(user)))
    if info["pass_key"] and password:
        lines.append("%s=%s" % (info["pass_key"], shell_quote(password)))
    lines.append("ACME_DDNS_PROVIDER=%s" % provider)
    ok, err = write_env_text("\n".join(lines) + "\n")
    if not ok:
        respond(False, msg="写入配置失败" + (("：" + err) if err else ""))
        return
    respond(True, {"provider": provider, "user": user})


def do_set_cron(p):
    try:
        sec = int(p.get("interval", "0"))
    except ValueError:
        respond(False, msg="无效的续期周期")
        return
    if sec not in CRON_LABELS:
        respond(False, msg="无效的续期周期")
        return
    text = read_env_text()
    ok, err = write_env_text(set_env_key(text, "ACME_CRON_INTERVAL_SECONDS", str(sec)))
    if not ok:
        respond(False, msg="写入配置失败" + (("：" + err) if err else ""))
        return
    respond(True, {"cron_seconds": sec, "cron_label": CRON_LABELS[sec]})


def do_issue(p):
    domain = (p.get("domain") or "").strip().lower()
    if not DOMAIN_RE.match(domain):
        respond(False, msg="域名格式无效")
        return
    code, out, err = run_ctl(["issue", domain])
    if code == 3:
        respond(False, msg="已有任务在执行，请稍后再试")
        return
    if code != 0:
        respond(False, msg=(err or out or "签发提交失败").strip()[:200])
        return
    respond(True, {"message": "已提交签发，正在后台申请…"})


def do_download(p):
    domain = (p.get("domain") or "").strip().lower()
    if not DOMAIN_RE.match(domain):
        respond(False, msg="域名格式无效")
        return
    code, out, err = run_ctl_bin(["pack", domain])
    if code == 4:
        respond(False, msg="还没有证书文件。若刚点过签发，请等一两分钟再下载；若一直没有，说明签发失败，请看套件日志。")
        return
    if code != 0 or not out:
        respond(False, msg=(err or "打包证书失败").strip()[:200])
        return
    name = domain.replace("*", "_wildcard_") + "-certs.tgz"
    respond(True, {"filename": name, "b64": base64.b64encode(out).decode("ascii")})


def do_log():
    code, out, err = run_ctl(["log"])
    if code != 0 and not out:
        respond(False, msg=(err or "读取日志失败").strip()[:200])
        return
    text = out or "(空)"
    if len(text) > 40000:
        text = text[-40000:]
    respond(True, {"text": text})


def apex_of(domain):
    return domain[2:] if domain.startswith("*.") else domain


def cookie_sid():
    raw = os.environ.get("HTTP_COOKIE") or ""
    for part in raw.split(";"):
        k, _, v = part.strip().partition("=")
        if k == "id":
            return v.strip()
    return ""


def curl_bin():
    for c in ("/usr/bin/curl", "/bin/curl"):
        if os.path.isfile(c):
            return c
    return "curl"


def cert_paths(apex):
    for d in (os.path.join(CERT_ROOT, apex), os.path.join(CERT_ROOT, apex + "_ecc")):
        chain = os.path.join(d, "fullchain.cer")
        key = os.path.join(d, apex + ".key")
        if os.path.isfile(chain) and os.path.isfile(key):
            return d, chain, key, os.path.join(d, "ca.cer")
    return "", "", "", ""


def dsm_entry_bases():
    return [
        ("http://127.0.0.1:5000/webapi/entry.cgi", False),
        ("https://127.0.0.1:5001/webapi/entry.cgi", True),
    ]


def curl_out(args, insecure=False, timeout=25):
    cmd = [curl_bin(), "-sS", "--max-time", str(timeout - 5)]
    if insecure:
        cmd.append("-k")
    cmd.extend(args)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout or "", r.stderr or ""
    except Exception as e:
        return 1, "", str(e)


def parse_json(text):
    try:
        return json.loads(text)
    except Exception:
        return None


def do_deploy(p):
    domain = (p.get("domain") or "").strip().lower()
    if not DOMAIN_RE.match(domain):
        respond(False, msg="域名格式无效")
        return
    apex = apex_of(domain)
    _dir, chain, key, ca = cert_paths(apex)
    if not chain:
        respond(False, msg="还没有证书文件")
        return
    sid = cookie_sid()
    token = (p.get("SynoToken") or "").strip()
    if not sid:
        respond(False, msg="无法获取登录会话，请重新登录 DSM")
        return
    auth = ["-b", "id=%s" % sid]
    if token:
        auth += ["-H", "X-SYNO-TOKEN: %s" % token]
    cert_id = ""
    used_base = ""
    used_insecure = False
    body = None
    for base, insecure in dsm_entry_bases():
        q = "api=SYNO.Core.Certificate.CRT&method=list&version=1&_sid=%s" % sid
        if token:
            q += "&SynoToken=%s" % token
        code, out, err = curl_out(auth + ["-d", q, base], insecure=insecure)
        body = parse_json(out)
        if body and body.get("success"):
            used_base, used_insecure = base, insecure
            break
        body = None
    if not body:
        respond(False, msg="无法连接 DSM 证书接口")
        return
    data = body.get("data") or {}
    certs = data.get("certificates") or data.get("certs") or []
    for c in certs:
        if (c.get("desc") or "") == apex:
            cert_id = c.get("id") or ""
            break
    form = auth + [
        "-F", "key=@%s;filename=%s.key" % (key, apex),
        "-F", "cert=@%s;filename=fullchain.cer" % chain,
    ]
    if os.path.isfile(ca):
        form += ["-F", "inter_cert=@%s;filename=ca.cer" % ca]
    form += ["-F", "id=%s" % cert_id, "-F", "desc=%s" % apex]
    url = "%s?api=SYNO.Core.Certificate&method=import&version=1&_sid=%s" % (used_base, sid)
    if token:
        url += "&SynoToken=%s" % token
    code, out, err = curl_out(form + [url], insecure=used_insecure)
    parsed = parse_json(out)
    if parsed and parsed.get("success"):
        respond(True, {"message": "已写入 DSM 证书（%s）" % apex})
        return
    msg = err or out or "导入失败"
    if parsed and parsed.get("error"):
        msg = "DSM 拒绝导入（code=%s）" % (parsed.get("error") or {}).get("code", "")
    respond(False, msg=str(msg).strip()[:200])


def main():
    if not authenticate():
        respond(False, msg="未登录 DSM")
        return
    p = params()
    method = p.get("method", "get")
    if method == "get":
        do_get()
    elif method == "set_ddns":
        do_set_ddns(p)
    elif method == "set_cron":
        do_set_cron(p)
    elif method == "issue":
        do_issue(p)
    elif method == "deploy":
        do_deploy(p)
    elif method == "download":
        do_download(p)
    elif method == "log":
        do_log()
    else:
        respond(False, msg="未知方法")


if __name__ == "__main__":
    main()
