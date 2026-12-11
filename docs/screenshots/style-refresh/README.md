# 样式更新回归截图

这些截图来自真实 Django 页面，覆盖登录、注册、首页、景点、攻略、路线规划、路线结果、个人中心和发布攻略。

截图视口：

- 桌面 `1440x900`
- 手机 `390x844`

`capture-app.mjs` 使用 Chrome DevTools Protocol，不需要 npm。运行前先启动：

```powershell
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8001 --noreload
```

认证页面需要临时 Django 会话：

```powershell
$env:APP_ADMIN_SESSION="<普通登录会话>"
$env:APP_PLAN_SESSION="<路线所属用户会话>"
node docs/screenshots/style-refresh/capture-app.mjs
```

只重拍单页时可追加：

```powershell
$env:CAPTURE_PAGE="plan-success-results"
```
