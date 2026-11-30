"""프로젝트 루트 실행 진입점.

목적: `python main.py <명령>` 형태로 CLI를 실행할 수 있게 한다.
역할: src 폴더를 import 경로에 추가한 뒤 tripplanner.cli.main 을 호출한다.
사용처: 사용자가 터미널에서 직접 실행.
"""
import os
import sys

# src 레이아웃을 쓰므로 패키지 설치 없이도 import 되도록 경로를 직접 추가한다.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from tripplanner.cli import main  # noqa: E402  (경로 설정 이후 import 해야 하므로)

if __name__ == "__main__":
    sys.exit(main())
