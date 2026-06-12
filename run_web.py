"""AI 报关系统 — 一键启动 Web 管理面板。

用法:
    python run_web.py
    python run_web.py -p 8080

启动后在浏览器打开 http://localhost:5000 即可使用。
"""

import sys
import logging
from pathlib import Path

project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from email_monitor.web_server import create_app

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="AI 报关系统 Web 管理面板")
    parser.add_argument("-p", "--port", type=int, default=5000, help="Web 服务端口 (默认 5000)")
    parser.add_argument("--debug", action="store_true", help="调试模式")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    app = create_app()

    print()
    print("=" * 56)
    print("  AI 报关系统 - Web 管理面板")
    print(f"  访问地址: http://localhost:{args.port}")
    print()
    print("  使用说明:")
    print("     1. 浏览器打开上面这个地址")
    print("     2. 点击「启动监控」开始监控邮箱")
    print("     3. 页面会实时显示邮件处理和标准单生成")
    print("     4. 可随时修改轮询间隔")
    print("     5. 按 Ctrl+C 关闭服务")
    print("=" * 56)
    print()

    app.run(host="0.0.0.0", port=args.port, debug=args.debug)
