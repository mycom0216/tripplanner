"""`python -m tripplanner` 진입점.

목적: 패키지를 모듈로 실행할 수 있게 한다.
역할: cli.main 을 호출하고 종료 코드를 반환한다.
사용처: `python -m tripplanner <명령>` (PYTHONPATH=src 필요).
"""
import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
