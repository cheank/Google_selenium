"""
配置文件
存放默认配置、常量等
"""

# 默认配置
DEFAULT_GRAPHQL_URL = "https://www.kuaishou.com/graphql"
DEFAULT_BROWSER_ID = 1
DEFAULT_BROWSER_NAME = "default"
DEFAULT_SESSION_DIR = "sessions"
DEFAULT_LOGIN_URL = "https://www.kuaishou.com"
DEFAULT_LOGIN_WAIT_TIME = 30  # 秒

# Chrome 性能/隐蔽参数（保留必要优化，同时不影响网页功能）
CHROME_PERFORMANCE_ARGS = [
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--disable-infobars",
    "--disable-blink-features=AutomationControlled",
    "--start-maximized",
    "--window-size=1280,720",
]

# 自定义 User-Agent，避免默认 webdriver UA 导致检测
CHROME_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/118.0.5993.90 Safari/537.36"
)

# Chrome 首选项配置（保留基本功能，仅关闭常见干扰）
CHROME_PREFS = {
    "profile.default_content_setting_values.notifications": 2,
    "credentials_enable_service": False,
    "profile.password_manager_enabled": False,
}

# Chrome 实验性选项
CHROME_EXPERIMENTAL_OPTIONS = {
    "excludeSwitches": ["enable-automation", "enable-logging"],
    "useAutomationExtension": False,
}

# 浏览器注入脚本，隐藏 webdriver 痕迹，防止被检测
STEALTH_JS_SNIPPET = """
Object.defineProperty(navigator, 'webdriver', {
  get: () => undefined,
});
window.chrome = window.chrome || { runtime: {} };
Object.defineProperty(navigator, 'languages', {
  get: () => ['zh-CN', 'zh', 'en'],
});
Object.defineProperty(navigator, 'plugins', {
  get: () => [1, 2, 3, 4, 5],
});
"""

# 监听相关配置
LISTEN_POLL_INTERVAL = 0.2  # 轮询间隔（秒）
SESSION_LOAD_WAIT_TIME = 0.3  # Session 加载等待时间（秒）


