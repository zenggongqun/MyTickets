# 12306 Browser Automation

这个项目现在包含两部分：

- 一个基于浏览器自动化的 12306 抢票模块
- 一个基于 Flask + SQLAlchemy 的管理后台，用来维护账号、抢票任务和运行记录

自动化模块不会绕过验证码或风控，也不会自动支付。即使配置了账号密码，短信核验、扫码确认、验证码和支付仍可能需要你本人在浏览器里完成。

脚本支持复用登录态：首次手动登录成功后，会把 Cookie/session 保存到 `auth.storage_state_path`，后续运行会优先尝试复用。如果 12306 登录态过期，脚本会重新打开登录页让你手动登录。

## 安装

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m playwright install chromium
```

后台默认使用内置 `SQLite`，不需要额外安装数据库。

默认会在项目目录生成本地数据库文件：`mytickets.db`。

如果你后面想切换到 MySQL，再设置环境变量：

```powershell
$env:DATABASE_URL = "mysql+pymysql://root:password@127.0.0.1:3306/mytickets?charset=utf8mb4"
```

如果配置里使用 `browser.channel: chrome`，需要本机已安装 Chrome。否则可以把该字段删掉，让 Playwright 使用自带 Chromium。

## Web 管理后台

初始化数据库：

```powershell
.\.venv\Scripts\python.exe -c "from webapp import app; ctx=app.app_context(); ctx.push(); from app.extensions import db; db.create_all(); print('db ok')"
```

启动后台：

```powershell
.\.venv\Scripts\python.exe webapp.py
```

页面包括：

- `账号管理`：维护用户名、密码、登录态文件，支持测试登录
- `抢票任务`：维护行程配置并手工触发抢票
- `运行记录`：查看每次执行状态和日志

## CLI 配置

复制示例配置：

```powershell
Copy-Item config.example.yaml config.yaml
```

按需修改 `config.yaml`：

- `trip.from_name` / `trip.from_code`：出发站和电报码，例如深圳北 `SZQ`
- `trip.to_name` / `trip.to_code`：到达站和电报码，例如广州南 `IZQ`
- `trip.date`：乘车日期
- `passenger.name`：乘车人姓名，必须已存在于 12306 常用乘车人列表
- `order.preferred_trains`：优先车次列表
- `order.min_departure_time` / `order.max_departure_time`：发车时间过滤
- `order.seat_type`：例如 `二等座`
- `order.seat_preference`：可选 `A/B/C/D/F`
- `account.username` / `account.password`：可选，脚本会自动填表并点击登录
- `auth.storage_state_path`：登录态保存位置
- `auth.user_data_dir`：可选浏览器用户目录，适合长期复用登录态

## CLI 运行

```powershell
python 12306_auto.py -c config.yaml
```

只测试登录流程：

```powershell
python 12306_auto.py -c config.yaml --login-only
```

运行后脚本会打开 12306 登录页。你需要手动登录，登录成功后脚本会继续：

1. 查询余票
2. 按配置筛选车次
3. 点击预订
4. 选择乘车人
5. 提交订单并确认
6. 停在网上支付页

到支付页后，请你本人点击 `网上支付` 并完成付款。

## 提前登录

方式一：使用默认 `storage_state_path`。

第一次运行时手动登录，脚本检测成功后会保存登录态：

```powershell
python 12306_auto.py -c config.yaml
```

下次运行会先访问个人中心检测登录态，如果未过期则直接查票。

方式二：使用持久浏览器目录。

在 `config.yaml` 里设置：

```yaml
auth:
  user_data_dir: .auth/browser_profile
  storage_state_path: null
  save_storage_state: false
```

这种方式会像普通浏览器配置目录一样保存 Cookie。仍然不建议把账号密码写入配置文件。

## 注意

- 12306 页面结构可能变化，若选择乘车人或确认按钮失败，需要调整选择器。
- 发车前很近的车次可能提示“互联网已停止办理业务”，脚本会按配置尝试下一个候选车次。
- 在完成支付或取消订单前，12306 可能不允许继续购买其他车票。
