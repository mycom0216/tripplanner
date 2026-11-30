"""서비스 계층 단위 테스트.

목적: 일정 충돌 검증, 예산 초과 경고, 준비물, 일정표 출력 등 핵심 로직을 검증한다.
역할: 각 테스트는 메모리 DB(:memory:)를 새로 만들어 서로 독립적으로 실행된다.
사용처: `python -m unittest discover -s tests`.
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from tripplanner.db import connect  # noqa: E402
from tripplanner.models import ValidationError  # noqa: E402
from tripplanner.seed import seed_sample  # noqa: E402
from tripplanner.service import TripService  # noqa: E402


class ServiceTestCase(unittest.TestCase):
    """공통 준비: 3일짜리 여행(2026-12-01~03, 예산 100만원) 하나를 만든다."""

    def setUp(self):
        """테스트마다 새 메모리 DB 와 여행을 만든다."""
        self.conn = connect(":memory:")
        self.svc = TripService(self.conn)
        self.tid = self.svc.create_trip("테스트 여행", "부산", "2026-12-01", "2026-12-03", 1_000_000)

    def tearDown(self):
        """연결을 닫는다."""
        self.conn.close()


class TripTests(ServiceTestCase):
    """여행 생성 관련 테스트."""

    def test_create_trip_and_list(self):
        """여행이 저장되고 목록에서 조회된다."""
        trips = self.svc.list_trips()
        self.assertEqual(len(trips), 1)
        self.assertEqual(trips[0]["destination"], "부산")

    def test_end_before_start_rejected(self):
        """종료일이 시작일보다 빠르면 거부한다."""
        with self.assertRaises(ValidationError):
            self.svc.create_trip("x", "y", "2026-12-05", "2026-12-01")

    def test_bad_date_format_rejected(self):
        """날짜 형식이 틀리면 거부한다."""
        with self.assertRaises(ValidationError):
            self.svc.create_trip("x", "y", "2026/12/01", "2026-12-02")

    def test_trip_days(self):
        """여행 일수가 시작~종료 포함 3일이다."""
        self.assertEqual(len(self.svc.trip_days(self.tid)), 3)


class ActivityTests(ServiceTestCase):
    """일정과 이동시간 충돌 검증 테스트."""

    def test_add_activity_ok(self):
        """충돌 없는 일정은 저장된다."""
        self.svc.add_activity(self.tid, "2026-12-01", "09:00", "10:00", "A")
        self.assertEqual(len(self.svc.list_activities(self.tid)), 1)

    def test_overlap_rejected(self):
        """시간이 겹치는 일정은 거부된다."""
        self.svc.add_activity(self.tid, "2026-12-01", "09:00", "11:00", "A")
        with self.assertRaises(ValidationError):
            self.svc.add_activity(self.tid, "2026-12-01", "10:30", "12:00", "B")

    def test_travel_time_conflict_rejected(self):
        """시간은 안 겹쳐도 이동 시간이 모자라면 거부된다."""
        self.svc.add_activity(self.tid, "2026-12-01", "09:00", "10:00", "A")
        with self.assertRaises(ValidationError) as cm:
            # 10:00 종료 후 10:20 시작인데 이동 30분 필요 -> 부족
            self.svc.add_activity(self.tid, "2026-12-01", "10:20", "11:00", "B", travel_minutes=30)
        self.assertIn("이동", str(cm.exception))

    def test_exact_travel_time_allowed(self):
        """이동 시간이 정확히 맞으면(경계값) 허용된다."""
        self.svc.add_activity(self.tid, "2026-12-01", "09:00", "10:00", "A")
        self.svc.add_activity(self.tid, "2026-12-01", "10:30", "11:00", "B", travel_minutes=30)
        self.assertEqual(len(self.svc.list_activities(self.tid)), 2)

    def test_insert_before_existing_checks_next(self):
        """기존 일정보다 앞에 끼워 넣을 때 뒤 일정의 이동시간도 검사한다."""
        self.svc.add_activity(self.tid, "2026-12-01", "12:00", "13:00", "점심", travel_minutes=40)
        with self.assertRaises(ValidationError):
            # 새 일정 종료 11:30 + 점심까지 이동 40분 = 12:10 > 12:00
            self.svc.add_activity(self.tid, "2026-12-01", "10:00", "11:30", "오전")

    def test_different_day_no_conflict(self):
        """다른 날짜의 같은 시간대는 충돌이 아니다."""
        self.svc.add_activity(self.tid, "2026-12-01", "09:00", "10:00", "A")
        self.svc.add_activity(self.tid, "2026-12-02", "09:00", "10:00", "B")
        self.assertEqual(len(self.svc.list_activities(self.tid)), 2)

    def test_date_outside_trip_rejected(self):
        """여행 기간 밖의 날짜는 거부된다."""
        with self.assertRaises(ValidationError):
            self.svc.add_activity(self.tid, "2026-12-10", "09:00", "10:00", "A")

    def test_end_before_start_rejected(self):
        """종료 시각이 시작 이전이면 거부된다."""
        with self.assertRaises(ValidationError):
            self.svc.add_activity(self.tid, "2026-12-01", "10:00", "09:00", "A")

    def test_place_of_other_trip_rejected(self):
        """다른 여행의 장소를 연결하면 거부된다."""
        other = self.svc.create_trip("다른", "서울", "2026-12-01", "2026-12-02")
        pid = self.svc.add_place(other, "남산")
        with self.assertRaises(ValidationError):
            self.svc.add_activity(self.tid, "2026-12-01", "09:00", "10:00", "A", place_id=pid)

    def test_find_conflicts_detects_direct_db_insert(self):
        """DB 에 직접 넣은 충돌 데이터를 check 로직이 찾아낸다."""
        self.conn.executemany(
            "INSERT INTO activities(trip_id, day_date, start_time, end_time, travel_minutes, title) "
            "VALUES (?,?,?,?,?,?)",
            [(self.tid, "2026-12-01", "09:00", "10:00", 0, "A"),
             (self.tid, "2026-12-01", "09:30", "10:30", 0, "B")])
        self.conn.commit()
        self.assertEqual(len(self.svc.find_conflicts(self.tid)), 1)

    def test_delete_activity(self):
        """삭제 후 같은 시간에 다시 넣을 수 있다."""
        aid = self.svc.add_activity(self.tid, "2026-12-01", "09:00", "10:00", "A")
        self.svc.delete_activity(aid)
        self.svc.add_activity(self.tid, "2026-12-01", "09:00", "10:00", "A2")
        with self.assertRaises(ValidationError):
            self.svc.delete_activity(9999)


class BudgetTests(ServiceTestCase):
    """예산/지출/경고 테스트."""

    def test_no_warning_within_budget(self):
        """예산 이내 지출은 경고가 없다."""
        self.svc.set_budget(self.tid, "FOOD", 100_000)
        _, warnings = self.svc.add_expense(self.tid, "FOOD", 50_000, "2026-12-01")
        self.assertEqual(warnings, [])

    def test_category_over_budget_warns(self):
        """카테고리 예산을 넘기면 경고가 나오지만 기록은 저장된다."""
        self.svc.set_budget(self.tid, "FOOD", 100_000)
        self.svc.add_expense(self.tid, "FOOD", 80_000, "2026-12-01")
        _, warnings = self.svc.add_expense(self.tid, "FOOD", 30_000, "2026-12-02")
        self.assertEqual(len(warnings), 1)
        self.assertIn("식비", warnings[0])
        self.assertEqual(len(self.svc.list_expenses(self.tid)), 2)

    def test_exactly_equal_budget_not_over(self):
        """지출이 예산과 정확히 같으면 초과가 아니다(경계값)."""
        self.svc.set_budget(self.tid, "FOOD", 100_000)
        _, warnings = self.svc.add_expense(self.tid, "FOOD", 100_000, "2026-12-01")
        self.assertEqual(warnings, [])

    def test_total_budget_over_warns(self):
        """총예산을 넘기면 전체 경고가 나온다."""
        _, warnings = self.svc.add_expense(self.tid, "SHOPPING", 1_200_000, "2026-12-01")
        self.assertTrue(any("총예산 초과" in w for w in warnings))

    def test_expense_without_budget_is_over(self):
        """예산 미설정 카테고리에 지출하면 초과로 경고한다."""
        _, warnings = self.svc.add_expense(self.tid, "ETC", 1_000, "2026-12-01")
        self.assertTrue(any("기타" in w for w in warnings))

    def test_budget_status_sums_multiple_expenses(self):
        """여러 지출이 카테고리별로 올바르게 합산된다."""
        self.svc.set_budget(self.tid, "FOOD", 100_000)
        self.svc.add_expense(self.tid, "FOOD", 10_000, "2026-12-01")
        self.svc.add_expense(self.tid, "FOOD", 20_000, "2026-12-02")
        st = {s.code: s for s in self.svc.budget_status(self.tid)}
        self.assertEqual(st["FOOD"].spent, 30_000)
        self.assertEqual(st["FOOD"].remaining, 70_000)

    def test_invalid_expense_rejected(self):
        """0원 지출, 알 수 없는 카테고리, 기간 밖 날짜는 거부된다."""
        with self.assertRaises(ValidationError):
            self.svc.add_expense(self.tid, "FOOD", 0, "2026-12-01")
        with self.assertRaises(ValidationError):
            self.svc.add_expense(self.tid, "NOPE", 1000, "2026-12-01")
        with self.assertRaises(ValidationError):
            self.svc.add_expense(self.tid, "FOOD", 1000, "2027-01-01")

    def test_set_budget_upsert(self):
        """같은 카테고리 예산을 다시 설정하면 덮어쓴다."""
        self.svc.set_budget(self.tid, "food", 100)
        self.svc.set_budget(self.tid, "FOOD", 200)
        st = {s.code: s for s in self.svc.budget_status(self.tid)}
        self.assertEqual(st["FOOD"].budget, 200)


class PackingAndExportTests(ServiceTestCase):
    """준비물과 일정표 출력 테스트."""

    def test_packing_progress(self):
        """체크하면 진행률이 올라가고 해제하면 내려간다."""
        a = self.svc.add_packing_item(self.tid, "여권")
        self.svc.add_packing_item(self.tid, "충전기", 2)
        self.svc.set_packed(a, True)
        self.assertEqual(self.svc.packing_progress(self.tid), (1, 2))
        self.svc.set_packed(a, False)
        self.assertEqual(self.svc.packing_progress(self.tid), (0, 2))

    def test_duplicate_packing_item_rejected(self):
        """같은 이름의 준비물은 중복 등록할 수 없다."""
        self.svc.add_packing_item(self.tid, "여권")
        with self.assertRaises(ValidationError):
            self.svc.add_packing_item(self.tid, "여권")

    def test_export_contains_sections(self):
        """일정표 텍스트에 일자/예산/준비물 구역과 일정 없는 날이 표시된다."""
        pid = self.svc.add_place(self.tid, "해운대")
        self.svc.add_activity(self.tid, "2026-12-01", "09:00", "10:00", "산책", pid)
        self.svc.add_packing_item(self.tid, "우산")
        text = self.svc.export_itinerary(self.tid)
        self.assertIn("[Day 1] 2026-12-01", text)
        self.assertIn("09:00-10:00 산책 @ 해운대", text)
        self.assertIn("(일정 없음)", text)
        self.assertIn("--- 예산 ---", text)
        self.assertIn("[ ] 우산 x1", text)

    def test_seed_is_idempotent(self):
        """시드를 두 번 실행해도 샘플 여행은 하나만 생긴다."""
        a = seed_sample(self.svc)
        b = seed_sample(self.svc)
        self.assertEqual(a, b)
        self.assertEqual(len(self.svc.find_conflicts(a)), 0)
        self.assertTrue(self.svc.budget_warnings(a))  # 샘플은 식비 초과 상태


if __name__ == "__main__":
    unittest.main()
