"""SQLite 연결 모듈.

목적: DB 파일을 열고 스키마(schema.sql)를 자동 생성한다.
역할: 외래키 활성화, Row 팩토리 설정, 스키마 실행.
사용처: cli.main, 테스트(":memory:" DB).
"""
import os
import sqlite3

# schema.sql 은 이 파일과 같은 폴더에 있다.
SCHEMA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schema.sql")


def connect(db_path: str) -> sqlite3.Connection:
    """DB에 연결하고 스키마를 보장한다.

    인자: db_path - DB 파일 경로 또는 ":memory:".
    반환: sqlite3.Connection (row_factory=Row, foreign_keys=ON).
    예외: sqlite3.Error - 파일을 열 수 없거나 스키마 실행 실패 시.
    """
    # 파일 DB는 상위 폴더가 없으면 연결이 실패하므로 먼저 만든다.
    if db_path != ":memory:":
        parent = os.path.dirname(os.path.abspath(db_path))
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(db_path)
    # 컬럼명으로 접근(row["name"]) 가능하게 한다.
    conn.row_factory = sqlite3.Row
    # SQLite 는 기본적으로 외래키 검사를 끄므로 연결마다 켜야 한다.
    conn.execute("PRAGMA foreign_keys = ON")
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        conn.executescript(f.read())
    return conn
