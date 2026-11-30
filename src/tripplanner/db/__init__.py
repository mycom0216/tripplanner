"""db 하위 패키지.

목적: SQLite 연결과 스키마 초기화를 모아 둔다.
역할: connect 함수를 외부에 노출한다.
사용처: service, cli, tests.
"""
from .connection import connect, SCHEMA_PATH

__all__ = ["connect", "SCHEMA_PATH"]
