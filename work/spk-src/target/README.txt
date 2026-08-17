acme.sh 原生套件（不依赖 Docker） — DSM 7.2

【程序位置】
  /var/packages/acmesh/var/acme.sh/     # acme.sh 程序
  /var/packages/acmesh/var/acme.env     # 配置（DDNS 凭据、续期周期）
  /var/packages/acmesh/var/acme.log     # 日志
  /var/packages/acmesh/var/<域名>_ecc/  # 已签发证书（fullchain.cer）
  /usr/syno/synoman/webman/3rdparty/acmesh/  # DSM 桌面配置页

【配置入口】
  登录 DSM 后点击桌面「acme.sh」图标。

【DDNS 凭据】
  安装向导或配置页填写服务商与用户名/密码，写入 acme.env。
  腾讯云 DNS：用户名填 SecretId，密码填 SecretKey。

【证书域名】
  在配置页填写根域名并签发，同时申请 example.com 与 *.example.com。
  成功后用当前管理员会话把 fullchain.cer 写入 DSM 证书。

【自动续期】
  守护进程按配置页周期执行 acme.sh --cron：半个月 / 一个月（默认）/ 三个月。
