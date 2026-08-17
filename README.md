# acme.sh for Synology DSM 7.2

把官方 [acme.sh](https://github.com/acmesh-official/acme.sh) 打成 **DSM 原生套件**（纯 shell，不依赖 Docker / Container Manager）。

当前交付：[`outputs/acmesh-1.1.0-0035.spk`](outputs/acmesh-1.1.0-0035.spk)

## 功能

- DSM 桌面窗口配置（不依赖 Web Station / PHP）
- Let's Encrypt 签发与续期
- DNS-01 验证：FreeDNS、DuckDNS、Cloudflare、腾讯云 DNS、DNSPod、Aliyun、Hurricane Electric、GoDaddy、Vultr
- 填根域名时同时签发 `example.com` 和 `*.example.com`
- 「已签发」只列出真正有 `fullchain.cer` 的域名
- 签发成功后，用**当前登录的管理员会话**把 `fullchain.cer` 写入「控制面板 → 安全性 → 证书」
- 守护进程按周期执行 `acme.sh --cron`：半个月 / 一个月（默认）/ 三个月

套件以包用户 `sc-acmesh` 运行（DSM 不允许第三方套件以 root 安装）。

## 安装

1. 套件中心 → 设置 → 常规，信任级别改为「任意发行者」
2. 手动安装 `outputs/acmesh-1.1.0-0035.spk`
3. 启动套件，退出 DSM 再登录（避免缓存旧窗口脚本）
4. 打开桌面 **acme.sh** 图标

## 使用

1. 选择服务商，填写用户名/密码后点「保存」  
   - 腾讯云 DNS：用户名为 `SecretId`，密码为 `SecretKey`（不要再用旧 DNSPod token）
2. 填写证书域名（如 `example.com`），点「签发域名」
3. 等待后台申请完成；成功后会自动导入 DSM，描述名默认为根域名
4. 可「下载证书」或「查看日志」

签发走 DNS-01，NAS 必须能访问对应服务商 API。例如 FreeDNS 需要能打开 `https://freedns.afraid.org`；访问不了就换 Cloudflare / 腾讯云 DNS 等。

## 路径

| 路径 | 说明 |
| --- | --- |
| `/var/packages/acmesh/var/acme.sh/` | acme.sh 程序 |
| `/var/packages/acmesh/var/acme.env` | 凭据与续期周期 |
| `/var/packages/acmesh/var/acme.log` | 签发/续期日志 |
| `/var/packages/acmesh/var/<域名>_ecc/` | 证书（含 `fullchain.cer`） |

SSH 包装命令（自动带 `--home`）：

```sh
acme --list
tail -f /var/packages/acmesh/var/acme.log
```

## 从源码打包

```sh
./work/build-spk.sh
```

产物在 `outputs/acmesh-<version>.spk`。源码在 `work/spk-src/`。

## 升级 / 卸载

- 升级：直接手动安装新 SPK。保留 `acme.env` 和已有证书。
- 卸载：配置与证书默认留在 `/var/packages/acmesh`。彻底删除：`rm -rf /var/packages/acmesh`
