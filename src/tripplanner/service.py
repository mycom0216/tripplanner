"""비즈니스 로직(서비스) 모듈.

목적: 여행·일정·예산·지출·준비물에 대한 모든 업무 규칙을 한 곳에 모은다.
역할: 입력 검증, 이동 시간을 고려한 일정 충돌 검사, 예산 초과 경고, 일정표 텍스트 생성.
사용처: cli.py (명령 실행), seed.py (샘플 데이터), tests (단위 테스트).
설계: SQL 은 모두 이 모듈에서만 실행하고 CLI 는 출력만 담당한다.
"""
import sqlite3
from datetime import date, datetime, timedelta
from typing import List, Optional, Tuple

from .models import BudgetStatus, Conflict, ValidationError


# ---------------------------------------------------------------- 입력 검증 보조 함수
def parse_date(value: str) -> date:
    """'YYYY-MM-DD' 문자열을 date 로 변환한다.

    인자: value - 날짜 문자열.
    반환: datetime.date.
    예외: ValidationError - 형식이 올바르지 않을 때.
    """
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        raise ValidationError(f"날짜 형식이 올바르지 않습니다(YYYY-MM-DD): {value}")


# 화면에서 받은 시각을 분 단위로 바꾸면 같은 날 일정끼리 비교하기 쉽습니다.
# 분으로 바꾸는 함수와 날짜·하루의 경계를 처리하는 서비스 로직은 역할이 다릅니다.
def parse_minutes(value: str) -> int:
    """'HH:MM' 문자열을 하루 0시 기준 분(minute)으로 변환한다.

    인자: value - 시각 문자열.
    반환: 0~1439 사이 정수.
    예외: ValidationError - 형식이 올바르지 않을 때.
    """
    try:
        t = datetime.strptime(value, "%H:%M")
    except (ValueError, TypeError):
        raise ValidationError(f"시각 형식이 올바르지 않습니다(HH:MM): {value}")
    return t.hour * 60 + t.minute


def fmt_minutes(minutes: int) -> str:
    """분 값을 'HH:MM' 으로 되돌린다 (메시지 출력용)."""
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def fmt_won(amount: int) -> str:
    """금액을 천 단위 구분 + '원' 형태로 만든다."""
    return f"{amount:,}원"


class TripService:
    """여행 계획 서비스.

    인자: conn - db.connect 로 만든 sqlite3.Connection.
    """

    def __init__(self, conn: sqlite3.Connection):
        """연결 객체를 보관한다."""
        self.conn = conn

    # ------------------------------------------------------------ 여행
    def create_trip(self, name: str, destination: str, start_date: str,
                    end_date: str, total_budget: int = 0) -> int:
        """여행을 생성한다.

        인자: name 여행명, destination 목적지, start_date/end_date 기간, total_budget 총예산(원).
        반환: 새 trip id.
        예외: ValidationError - 이름 공백, 날짜 형식 오류, 종료일이 시작일보다 앞, 예산 음수.
        """
        if not name or not name.strip():
            raise ValidationError("여행 이름은 비워 둘 수 없습니다.")
        if not destination or not destination.strip():
            raise ValidationError("목적지는 비워 둘 수 없습니다.")
        s, e = parse_date(start_date), parse_date(end_date)
        if e < s:
            raise ValidationError("종료일은 시작일보다 빠를 수 없습니다.")
        if total_budget < 0:
            raise ValidationError("총예산은 0 이상이어야 합니다.")
        cur = self.conn.execute(
            "INSERT INTO trips(name, destination, start_date, end_date, total_budget) "
            "VALUES (?,?,?,?,?)",
            (name.strip(), destination.strip(), s.isoformat(), e.isoformat(), total_budget),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_trip(self, trip_id: int) -> sqlite3.Row:
        """여행 한 건을 조회한다.

        예외: ValidationError - 해당 id 의 여행이 없을 때.
        """
        row = self.conn.execute("SELECT * FROM trips WHERE id=?", (trip_id,)).fetchone()
        if row is None:
            raise ValidationError(f"존재하지 않는 여행입니다: {trip_id}")
        return row

    def list_trips(self) -> List[sqlite3.Row]:
        """모든 여행을 시작일 순으로 반환한다."""
        return self.conn.execute("SELECT * FROM trips ORDER BY start_date, id").fetchall()

    def set_total_budget(self, trip_id: int, total_budget: int) -> None:
        """여행 총예산을 변경한다 (예외: 여행 없음/음수 예산 시 ValidationError)."""
        self.get_trip(trip_id)
        if total_budget < 0:
            raise ValidationError("총예산은 0 이상이어야 합니다.")
        self.conn.execute("UPDATE trips SET total_budget=? WHERE id=?", (total_budget, trip_id))
        self.conn.commit()

    def trip_days(self, trip_id: int) -> List[date]:
        """여행 기간의 모든 날짜를 순서대로 반환한다 (Day 1, Day 2 ... 계산용)."""
        t = self.get_trip(trip_id)
        s, e = parse_date(t["start_date"]), parse_date(t["end_date"])
        return [s + timedelta(days=i) for i in range((e - s).days + 1)]

    # ------------------------------------------------------------ 장소
    def add_place(self, trip_id: int, name: str, address: Optional[str] = None,
                  memo: Optional[str] = None) -> int:
        """장소를 등록한다.

        반환: place id.
        예외: ValidationError - 여행 없음, 이름 공백, 같은 여행 내 중복 이름.
        """
        self.get_trip(trip_id)
        if not name or not name.strip():
            raise ValidationError("장소 이름은 비워 둘 수 없습니다.")
        try:
            cur = self.conn.execute(
                "INSERT INTO places(trip_id, name, address, memo) VALUES (?,?,?,?)",
                (trip_id, name.strip(), address, memo),
            )
        except sqlite3.IntegrityError:
            # UNIQUE(trip_id, name) 위반 -> 사용자에게 이해하기 쉬운 메시지로 변환
            raise ValidationError(f"이미 등록된 장소입니다: {name}")
        self.conn.commit()
        return cur.lastrowid

    def list_places(self, trip_id: int) -> List[sqlite3.Row]:
        """여행의 장소 목록을 id 순으로 반환한다."""
        self.get_trip(trip_id)
        return self.conn.execute(
            "SELECT * FROM places WHERE trip_id=? ORDER BY id", (trip_id,)).fetchall()

    # ------------------------------------------------------------ 일정
    @staticmethod
    def _pair_conflict(a: dict, b: dict) -> Optional[str]:
        """시간순으로 a 다음에 b 가 오는 두 일정이 충돌하는지 검사한다.

        규칙: a 가 끝난 뒤 b 로 이동하는 시간(b.travel_minutes)까지 더해도
        b 시작 시각 이내여야 한다. (a.end + b.travel <= b.start)
        인자: a, b - {'id','title','start','end','travel'} (start/end 는 분 단위).
        반환: 충돌 설명 문자열 또는 None.
        """
        if a["end"] > b["start"]:
            # 이동시간과 무관하게 시간 자체가 겹침
            return (f"'{a['title']}'({fmt_minutes(a['start'])}-{fmt_minutes(a['end'])}) 와 "
                    f"'{b['title']}'({fmt_minutes(b['start'])}-{fmt_minutes(b['end'])}) 시간이 겹칩니다.")
        # 이동 시간은 출발 일정이 아니라 도착하는 일정의 속성이다. 부등호가 >라서 종료 시각에 바로 출발해 시작 시각에 정확히 도착할 수 있으면 허용한다.
        if a["end"] + b["travel"] > b["start"]:
            # 시간은 안 겹치지만 이동 시간이 모자란 경우 (이 프로젝트의 핵심 검증)
            need = b["travel"]
            have = b["start"] - a["end"]
            return (f"'{a['title']}' 종료({fmt_minutes(a['end'])}) 후 '{b['title']}' "
                    f"시작({fmt_minutes(b['start'])})까지 {have}분뿐인데 이동에 {need}분이 필요합니다.")
        return None

    def _day_rows(self, trip_id: int, day: str) -> List[dict]:
        """하루치 일정을 비교용 dict(분 단위) 리스트로 시간순 반환한다."""
        rows = self.conn.execute(
            "SELECT * FROM activities WHERE trip_id=? AND day_date=? "
            "ORDER BY start_time, id", (trip_id, day)).fetchall()
        return [{"id": r["id"], "title": r["title"],
                 "start": parse_minutes(r["start_time"]),
                 "end": parse_minutes(r["end_time"]),
                 "travel": r["travel_minutes"]} for r in rows]

    def _conflicts_of(self, items: List[dict]) -> List[Conflict]:
        """시간순 정렬된 일정 리스트에서 모든 쌍을 검사해 충돌 목록을 만든다.

        인접 쌍만 보면 긴 일정이 두 개 뒤까지 겹치는 경우를 놓치므로 모든 쌍(i<j)을 본다.
        """
        result = []
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                msg = self._pair_conflict(items[i], items[j])
                if msg:
                    result.append(Conflict(items[i]["id"], items[j]["id"], msg))
        return result

    def add_activity(self, trip_id: int, day_date: str, start_time: str, end_time: str,
                     title: str, place_id: Optional[int] = None,
                     travel_minutes: int = 0, memo: Optional[str] = None) -> int:
        """일정을 추가한다. 충돌이 있으면 저장하지 않는다.

        인자: day_date 날짜, start_time/end_time 'HH:MM', title 제목,
              place_id 장소(선택), travel_minutes 직전 일정에서 이 일정까지의 이동 시간(분).
        반환: activity id.
        예외: ValidationError - 여행 없음, 날짜가 여행 기간 밖, 시각 오류(종료<=시작),
              다른 여행의 장소, 이동시간 음수, 기존 일정과 시간/이동시간 충돌.
        """
        trip = self.get_trip(trip_id)
        d = parse_date(day_date).isoformat()
        if not (trip["start_date"] <= d <= trip["end_date"]):
            raise ValidationError(
                f"일정 날짜가 여행 기간({trip['start_date']}~{trip['end_date']})을 벗어납니다.")
        if not title or not title.strip():
            raise ValidationError("일정 제목은 비워 둘 수 없습니다.")
        s, e = parse_minutes(start_time), parse_minutes(end_time)
        if e <= s:
            raise ValidationError("종료 시각은 시작 시각보다 늦어야 합니다.")
        if travel_minutes < 0:
            raise ValidationError("이동 시간은 0 이상이어야 합니다.")
        if place_id is not None:
            p = self.conn.execute(
                "SELECT trip_id FROM places WHERE id=?", (place_id,)).fetchone()
            if p is None or p["trip_id"] != trip_id:
                raise ValidationError(f"이 여행에 속한 장소가 아닙니다: {place_id}")

        # 새 일정을 기존 일정과 함께 시간순으로 놓고, 새 일정이 낀 쌍만 검사한다.
        new = {"id": 0, "title": title.strip(), "start": s, "end": e, "travel": travel_minutes}
        items = self._day_rows(trip_id, d) + [new]
        # 시작 시각이 같으면 기존 일정이 먼저 오도록 (start, 새 일정 여부) 로 정렬
        items.sort(key=lambda x: (x["start"], x["id"] == 0))
        # 아직 DB ID가 없는 새 일정에 임시 ID 0을 붙였다. 충돌 전체 중 새 일정이 낀 쌍만 저장 조건으로 써서 기존 쌍 자체는 이 검사에서 제외한다.
        problems = [c.message for c in self._conflicts_of(items) if 0 in (c.first_id, c.second_id)]
        if problems:
            raise ValidationError("일정 충돌: " + " / ".join(problems))

        cur = self.conn.execute(
            "INSERT INTO activities(trip_id, place_id, day_date, start_time, end_time, "
            "travel_minutes, title, memo) VALUES (?,?,?,?,?,?,?,?)",
            (trip_id, place_id, d, fmt_minutes(s), fmt_minutes(e),
             travel_minutes, title.strip(), memo))
        self.conn.commit()
        return cur.lastrowid

    def delete_activity(self, activity_id: int) -> None:
        """일정을 삭제한다 (예외: 없는 id 이면 ValidationError)."""
        cur = self.conn.execute("DELETE FROM activities WHERE id=?", (activity_id,))
        if cur.rowcount == 0:
            raise ValidationError(f"존재하지 않는 일정입니다: {activity_id}")
        self.conn.commit()

    def list_activities(self, trip_id: int, day_date: Optional[str] = None) -> List[sqlite3.Row]:
        """일정을 날짜·시간순으로 반환한다 (장소명 place_name 포함).

        인자: day_date - 지정하면 그 날짜만.
        """
        self.get_trip(trip_id)
        sql = ("SELECT a.*, p.name AS place_name FROM activities a "
               "LEFT JOIN places p ON p.id = a.place_id WHERE a.trip_id=?")
        params: list = [trip_id]
        if day_date:
            sql += " AND a.day_date=?"
            params.append(parse_date(day_date).isoformat())
        sql += " ORDER BY a.day_date, a.start_time, a.id"
        return self.conn.execute(sql, params).fetchall()

    def find_conflicts(self, trip_id: int, day_date: Optional[str] = None) -> List[Conflict]:
        """저장된 일정 전체(또는 하루)의 충돌을 다시 검사한다.

        add_activity 가 충돌을 막지만, DB 를 직접 수정했거나 과거 데이터를 점검할 때 쓴다.
        """
        self.get_trip(trip_id)
        if day_date:
            days = [parse_date(day_date).isoformat()]
        else:
            days = [r["day_date"] for r in self.conn.execute(
                "SELECT DISTINCT day_date FROM activities WHERE trip_id=? ORDER BY day_date",
                (trip_id,))]
        out: List[Conflict] = []
        for d in days:
            out.extend(self._conflicts_of(self._day_rows(trip_id, d)))
        return out

    # ------------------------------------------------------------ 예산/지출
    def _check_category(self, code: str) -> str:
        """카테고리 코드를 대문자로 정규화하고 존재 여부를 확인한다 (없으면 ValidationError)."""
        code = (code or "").upper()
        if self.conn.execute("SELECT 1 FROM categories WHERE code=?", (code,)).fetchone() is None:
            valid = ", ".join(r["code"] for r in self.conn.execute("SELECT code FROM categories"))
            raise ValidationError(f"알 수 없는 카테고리입니다: {code} (사용 가능: {valid})")
        return code

    def list_categories(self) -> List[sqlite3.Row]:
        """카테고리 코드 목록을 반환한다."""
        return self.conn.execute("SELECT * FROM categories ORDER BY rowid").fetchall()

    def set_budget(self, trip_id: int, category: str, amount: int) -> None:
        """카테고리 예산을 설정한다 (이미 있으면 덮어쓴다 - UPSERT).

        예외: ValidationError - 여행/카테고리 없음, 음수 금액.
        """
        self.get_trip(trip_id)
        code = self._check_category(category)
        if amount < 0:
            raise ValidationError("예산은 0 이상이어야 합니다.")
        self.conn.execute(
            "INSERT INTO budgets(trip_id, category_code, amount) VALUES (?,?,?) "
            "ON CONFLICT(trip_id, category_code) DO UPDATE SET amount=excluded.amount",
            (trip_id, code, amount))
        self.conn.commit()

    # 예산과 실제 지출을 별도의 서브쿼리에서 읽으므로 지출 건수가 예산 금액을 늘리지 않는다. 예산을 안 잡은 분류는 이 화면에서 0원으로 간주해 실제 지출이 있으면 경고 대상이 된다.
    def budget_status(self, trip_id: int) -> List[BudgetStatus]:
        """카테고리별 예산 대비 지출 현황을 반환한다.

        예산이 없는 카테고리라도 지출이 있으면 포함한다(예산 0 으로 간주 -> 초과 경고).
        """
        self.get_trip(trip_id)
        rows = self.conn.execute(
            # 예산/지출을 각각 서브쿼리로 집계해야 JOIN 곱셈으로 금액이 부풀지 않는다.
            "SELECT c.code, c.name, "
            "  COALESCE((SELECT amount FROM budgets b WHERE b.trip_id=? AND b.category_code=c.code),0) AS budget, "
            "  COALESCE((SELECT SUM(amount) FROM expenses e WHERE e.trip_id=? AND e.category_code=c.code),0) AS spent "
            "FROM categories c ORDER BY c.rowid", (trip_id, trip_id)).fetchall()
        # 예산도 지출도 없는 카테고리는 보고서가 길어지므로 제외한다.
        return [BudgetStatus(r["code"], r["name"], r["budget"], r["spent"])
                for r in rows if r["budget"] or r["spent"]]

    def total_spent(self, trip_id: int) -> int:
        """여행의 총 지출 합계를 반환한다."""
        return self.conn.execute(
            "SELECT COALESCE(SUM(amount),0) FROM expenses WHERE trip_id=?", (trip_id,)).fetchone()[0]

    def add_expense(self, trip_id: int, category: str, amount: int, spent_on: str,
                    description: Optional[str] = None) -> Tuple[int, List[str]]:
        """지출을 기록하고 예산 초과 경고를 함께 반환한다.

        인자: category 카테고리 코드, amount 금액(1 이상), spent_on 지출일(여행 기간 내).
        반환: (expense id, 경고 메시지 리스트). 경고는 지출 자체를 막지 않는다.
        예외: ValidationError - 여행/카테고리 없음, 금액 0 이하, 날짜 오류/기간 밖.
        """
        trip = self.get_trip(trip_id)
        code = self._check_category(category)
        if amount <= 0:
            raise ValidationError("지출 금액은 1 이상이어야 합니다.")
        d = parse_date(spent_on).isoformat()
        if not (trip["start_date"] <= d <= trip["end_date"]):
            raise ValidationError(
                f"지출 날짜가 여행 기간({trip['start_date']}~{trip['end_date']})을 벗어납니다.")
        cur = self.conn.execute(
            "INSERT INTO expenses(trip_id, category_code, amount, spent_on, description) "
            "VALUES (?,?,?,?,?)", (trip_id, code, amount, d, description))
        self.conn.commit()
        return cur.lastrowid, self.budget_warnings(trip_id)

    def budget_warnings(self, trip_id: int) -> List[str]:
        """현재 시점의 예산 초과 경고 문장 목록을 만든다.

        - 카테고리 지출 > 카테고리 예산 이면 카테고리 경고
        - 총 지출 > 총예산(0 이면 미설정으로 검사 생략) 이면 전체 경고
        """
        warnings = []
        for s in self.budget_status(trip_id):
            if s.over:
                warnings.append(
                    f"[경고] {s.name} 예산 초과: 예산 {fmt_won(s.budget)}, "
                    f"지출 {fmt_won(s.spent)} ({fmt_won(-s.remaining)} 초과)")
        trip = self.get_trip(trip_id)
        spent = self.total_spent(trip_id)
        # total_budget 0 은 '미설정' 으로 보고 전체 경고를 내지 않는다.
        if trip["total_budget"] > 0 and spent > trip["total_budget"]:
            warnings.append(
                f"[경고] 총예산 초과: 총예산 {fmt_won(trip['total_budget'])}, "
                f"지출 {fmt_won(spent)} ({fmt_won(spent - trip['total_budget'])} 초과)")
        return warnings

    def list_expenses(self, trip_id: int) -> List[sqlite3.Row]:
        """지출 목록을 날짜·id 순으로 반환한다 (카테고리 이름 category_name 포함)."""
        self.get_trip(trip_id)
        return self.conn.execute(
            "SELECT e.*, c.name AS category_name FROM expenses e "
            "JOIN categories c ON c.code=e.category_code "
            "WHERE e.trip_id=? ORDER BY e.spent_on, e.id", (trip_id,)).fetchall()

    # ------------------------------------------------------------ 준비물
    def add_packing_item(self, trip_id: int, name: str, quantity: int = 1) -> int:
        """준비물을 추가한다 (예외: 이름 공백, 수량 < 1, 중복 이름 -> ValidationError)."""
        self.get_trip(trip_id)
        if not name or not name.strip():
            raise ValidationError("준비물 이름은 비워 둘 수 없습니다.")
        if quantity < 1:
            raise ValidationError("수량은 1 이상이어야 합니다.")
        try:
            cur = self.conn.execute(
                "INSERT INTO packing_items(trip_id, name, quantity) VALUES (?,?,?)",
                (trip_id, name.strip(), quantity))
        except sqlite3.IntegrityError:
            raise ValidationError(f"이미 등록된 준비물입니다: {name}")
        self.conn.commit()
        return cur.lastrowid

    def set_packed(self, item_id: int, packed: bool = True) -> None:
        """준비물 체크 상태를 바꾼다 (예외: 없는 id 이면 ValidationError)."""
        cur = self.conn.execute(
            "UPDATE packing_items SET is_packed=? WHERE id=?", (1 if packed else 0, item_id))
        if cur.rowcount == 0:
            raise ValidationError(f"존재하지 않는 준비물입니다: {item_id}")
        self.conn.commit()

    def list_packing(self, trip_id: int) -> List[sqlite3.Row]:
        """준비물을 미완료 먼저, 그 다음 id 순으로 반환한다."""
        self.get_trip(trip_id)
        return self.conn.execute(
            "SELECT * FROM packing_items WHERE trip_id=? ORDER BY is_packed, id",
            (trip_id,)).fetchall()

    def packing_progress(self, trip_id: int) -> Tuple[int, int]:
        """(챙긴 개수, 전체 개수) 를 반환한다."""
        row = self.conn.execute(
            "SELECT COALESCE(SUM(is_packed),0) AS done, COUNT(*) AS total "
            "FROM packing_items WHERE trip_id=?", (trip_id,)).fetchone()
        return row["done"], row["total"]

    # ------------------------------------------------------------ 일정표 출력
    def export_itinerary(self, trip_id: int) -> str:
        """여행 전체 일정표를 사람이 읽는 텍스트로 만든다.

        구성: 헤더 -> 일자별 일정(일정 없는 날도 표시) -> 예산 요약 -> 준비물 체크리스트.
        반환: 개행으로 이어진 문자열.
        """
        t = self.get_trip(trip_id)
        lines = [f"=== {t['name']} ({t['destination']}) ===",
                 f"기간: {t['start_date']} ~ {t['end_date']}  총예산: {fmt_won(t['total_budget'])}", ""]
        acts = self.list_activities(trip_id)
        for n, d in enumerate(self.trip_days(trip_id), start=1):
            day = d.isoformat()
            lines.append(f"[Day {n}] {day} ({'월화수목금토일'[d.weekday()]})")
            todays = [a for a in acts if a["day_date"] == day]
            if not todays:
                lines.append("  (일정 없음)")
            for a in todays:
                place = f" @ {a['place_name']}" if a["place_name"] else ""
                travel = f" [이동 {a['travel_minutes']}분]" if a["travel_minutes"] else ""
                lines.append(f"  {a['start_time']}-{a['end_time']} {a['title']}{place}{travel}")
            lines.append("")
        lines.append("--- 예산 ---")
        for s in self.budget_status(trip_id):
            mark = " (초과!)" if s.over else ""
            lines.append(f"  {s.name}: {fmt_won(s.spent)} / {fmt_won(s.budget)}{mark}")
        lines.append(f"  합계 지출: {fmt_won(self.total_spent(trip_id))} / {fmt_won(t['total_budget'])}")
        lines.append("")
        done, total = self.packing_progress(trip_id)
        lines.append(f"--- 준비물 ({done}/{total}) ---")
        for it in self.list_packing(trip_id):
            lines.append(f"  [{'x' if it['is_packed'] else ' '}] {it['name']} x{it['quantity']}")
        return "\n".join(lines)
