-- tripplanner 스키마. 앱 시작 시 connect() 가 실행한다 (IF NOT EXISTS 로 재실행 안전).
PRAGMA foreign_keys = ON;

-- 코드값: 지출/예산 카테고리
CREATE TABLE IF NOT EXISTS categories (
    code TEXT PRIMARY KEY,
    name TEXT NOT NULL
);

-- 여행
CREATE TABLE IF NOT EXISTS trips (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT    NOT NULL,
    destination  TEXT    NOT NULL,
    start_date   TEXT    NOT NULL,                 -- YYYY-MM-DD
    end_date     TEXT    NOT NULL,                 -- YYYY-MM-DD
    total_budget INTEGER NOT NULL DEFAULT 0 CHECK (total_budget >= 0),
    created_at   TEXT    NOT NULL DEFAULT (datetime('now','localtime')),
    CHECK (end_date >= start_date)
);

-- 장소
CREATE TABLE IF NOT EXISTS places (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id INTEGER NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    name    TEXT    NOT NULL,
    address TEXT,
    memo    TEXT,
    UNIQUE (trip_id, name)
);

-- 일자별 일정 (장소 + 시간)
-- 장소가 제거되어도 이미 적어 둔 일정 제목과 시간은 남긴다. 다른 여행의 장소를 쓰지 않는 검사는 서비스가 맡는다.
CREATE TABLE IF NOT EXISTS activities (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id        INTEGER NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    place_id       INTEGER REFERENCES places(id) ON DELETE SET NULL,
    day_date       TEXT    NOT NULL,               -- YYYY-MM-DD
    start_time     TEXT    NOT NULL,               -- HH:MM
    end_time       TEXT    NOT NULL,               -- HH:MM
    travel_minutes INTEGER NOT NULL DEFAULT 0 CHECK (travel_minutes >= 0),
    title          TEXT    NOT NULL,
    memo           TEXT,
    CHECK (end_time > start_time)
);
CREATE INDEX IF NOT EXISTS idx_activities_trip_day ON activities(trip_id, day_date, start_time);

-- 카테고리별 예산
CREATE TABLE IF NOT EXISTS budgets (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id       INTEGER NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    category_code TEXT    NOT NULL REFERENCES categories(code),
    amount        INTEGER NOT NULL CHECK (amount >= 0),
    UNIQUE (trip_id, category_code)
);

-- 지출 기록
CREATE TABLE IF NOT EXISTS expenses (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id       INTEGER NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    category_code TEXT    NOT NULL REFERENCES categories(code),
    amount        INTEGER NOT NULL CHECK (amount > 0),
    spent_on      TEXT    NOT NULL,                -- YYYY-MM-DD
    description   TEXT,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
);
CREATE INDEX IF NOT EXISTS idx_expenses_trip_cat ON expenses(trip_id, category_code);

-- 준비물 체크리스트
CREATE TABLE IF NOT EXISTS packing_items (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    trip_id   INTEGER NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    name      TEXT    NOT NULL,
    quantity  INTEGER NOT NULL DEFAULT 1 CHECK (quantity >= 1),
    is_packed INTEGER NOT NULL DEFAULT 0 CHECK (is_packed IN (0,1)),
    UNIQUE (trip_id, name)
);

-- 코드값 초기 데이터
INSERT OR IGNORE INTO categories (code, name) VALUES
    ('FOOD', '식비'),
    ('TRANSPORT', '교통'),
    ('LODGING', '숙박'),
    ('ACTIVITY', '관광/액티비티'),
    ('SHOPPING', '쇼핑'),
    ('ETC', '기타');
