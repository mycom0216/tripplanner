"""명령줄 인터페이스(CLI) 모듈.

목적: argparse 로 사용자 명령을 받아 TripService 를 호출하고 결과를 출력한다.
역할: 명령 파싱, 서비스 호출, 출력 포맷팅, 오류(ValidationError) 메시지 처리.
사용처: `python main.py <명령>` / `python -m tripplanner <명령>`.
"""
import argparse
import os
import sys
from typing import List, Optional

from . import __version__
from .db import connect
from .models import ValidationError
from .seed import seed_sample
from .service import TripService, fmt_won

# 프로젝트 루트(src/tripplanner/cli.py 기준 세 단계 위)의 data 폴더를 기본 DB 위치로 쓴다.
_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_DB = os.path.join(_ROOT, "data", "tripplanner.db")


def build_parser() -> argparse.ArgumentParser:
    """모든 하위 명령을 가진 argparse 파서를 만든다.

    반환: ArgumentParser. 하위 명령 이름은 args.command 에 담긴다.
    """
    p = argparse.ArgumentParser(prog="tripplanner", description="여행 일정·예산 관리 CLI")
    p.add_argument("--db", default=DEFAULT_DB, help="SQLite DB 파일 경로 (기본: data/tripplanner.db)")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="DB 와 스키마 생성")
    sub.add_parser("seed", help="샘플 여행 데이터 추가")
    sub.add_parser("category-list", help="카테고리 코드 목록")

    a = sub.add_parser("trip-add", help="여행 생성")
    a.add_argument("name"); a.add_argument("destination")
    a.add_argument("start", help="시작일 YYYY-MM-DD"); a.add_argument("end", help="종료일 YYYY-MM-DD")
    a.add_argument("--budget", type=int, default=0, help="총예산(원)")
    sub.add_parser("trip-list", help="여행 목록")

    a = sub.add_parser("place-add", help="장소 등록")
    a.add_argument("trip", type=int); a.add_argument("name")
    a.add_argument("--address"); a.add_argument("--memo")
    a = sub.add_parser("place-list", help="장소 목록")
    a.add_argument("trip", type=int)

    a = sub.add_parser("act-add", help="일정 추가(충돌 시 거부)")
    a.add_argument("trip", type=int); a.add_argument("date")
    a.add_argument("start", help="HH:MM"); a.add_argument("end", help="HH:MM")
    a.add_argument("title")
    a.add_argument("--place", type=int, help="장소 id")
    a.add_argument("--travel", type=int, default=0, help="직전 일정에서 이동 시간(분)")
    a.add_argument("--memo")
    a = sub.add_parser("act-list", help="일정 목록")
    a.add_argument("trip", type=int); a.add_argument("--date")
    a = sub.add_parser("act-del", help="일정 삭제")
    a.add_argument("activity", type=int)
    a = sub.add_parser("check", help="저장된 일정의 시간/이동시간 충돌 검사")
    a.add_argument("trip", type=int); a.add_argument("--date")

    a = sub.add_parser("budget-set", help="카테고리 예산 설정")
    a.add_argument("trip", type=int); a.add_argument("category"); a.add_argument("amount", type=int)
    a = sub.add_parser("expense-add", help="지출 기록 (예산 초과 시 경고)")
    a.add_argument("trip", type=int); a.add_argument("category")
    a.add_argument("amount", type=int); a.add_argument("date"); a.add_argument("--desc")
    a = sub.add_parser("expense-list", help="지출 목록")
    a.add_argument("trip", type=int)
    a = sub.add_parser("budget-report", help="카테고리별 예산 대비 지출 보고서")
    a.add_argument("trip", type=int)

    a = sub.add_parser("pack-add", help="준비물 추가")
    a.add_argument("trip", type=int); a.add_argument("name"); a.add_argument("--qty", type=int, default=1)
    a = sub.add_parser("pack-check", help="준비물 체크/해제")
    a.add_argument("item", type=int); a.add_argument("--uncheck", action="store_true")
    a = sub.add_parser("pack-list", help="준비물 체크리스트")
    a.add_argument("trip", type=int)

    a = sub.add_parser("export", help="일정표 텍스트 출력")
    a.add_argument("trip", type=int); a.add_argument("--out", help="파일로 저장할 경로")
    return p


def _run(args: argparse.Namespace, svc: TripService) -> None:
    """파싱된 명령을 실행한다.

    인자: args - 파싱 결과, svc - 서비스.
    예외: ValidationError - 업무 규칙 위반 (main 이 잡아서 메시지로 출력한다).
    """
    c = args.command
    if c == "init":
        print(f"DB 준비 완료: {args.db}")
    elif c == "seed":
        tid = seed_sample(svc)
        print(f"샘플 여행 준비 완료 (trip id={tid})")
    elif c == "category-list":
        for r in svc.list_categories():
            print(f"{r['code']:<10} {r['name']}")
    elif c == "trip-add":
        tid = svc.create_trip(args.name, args.destination, args.start, args.end, args.budget)
        print(f"여행 생성: id={tid}")
    elif c == "trip-list":
        for t in svc.list_trips():
            print(f"[{t['id']}] {t['name']} ({t['destination']}) {t['start_date']}~{t['end_date']} "
                  f"예산 {fmt_won(t['total_budget'])}")
    elif c == "place-add":
        print(f"장소 등록: id={svc.add_place(args.trip, args.name, args.address, args.memo)}")
    elif c == "place-list":
        for p in svc.list_places(args.trip):
            print(f"[{p['id']}] {p['name']} {p['address'] or ''}")
    elif c == "act-add":
        aid = svc.add_activity(args.trip, args.date, args.start, args.end, args.title,
                               args.place, args.travel, args.memo)
        print(f"일정 추가: id={aid}")
    elif c == "act-list":
        for a in svc.list_activities(args.trip, args.date):
            print(f"[{a['id']}] {a['day_date']} {a['start_time']}-{a['end_time']} {a['title']} "
                  f"@{a['place_name'] or '-'} (이동 {a['travel_minutes']}분)")
    elif c == "act-del":
        svc.delete_activity(args.activity)
        print("일정 삭제 완료")
    elif c == "check":
        conflicts = svc.find_conflicts(args.trip, args.date)
        if not conflicts:
            print("충돌 없음")
        for x in conflicts:
            print(f"충돌: {x.message}")
    elif c == "budget-set":
        svc.set_budget(args.trip, args.category, args.amount)
        print("예산 설정 완료")
    elif c == "expense-add":
        eid, warnings = svc.add_expense(args.trip, args.category, args.amount, args.date, args.desc)
        print(f"지출 기록: id={eid}")
        for w in warnings:
            print(w)
    elif c == "expense-list":
        for e in svc.list_expenses(args.trip):
            print(f"[{e['id']}] {e['spent_on']} {e['category_name']} {fmt_won(e['amount'])} "
                  f"{e['description'] or ''}")
    elif c == "budget-report":
        t = svc.get_trip(args.trip)
        for s in svc.budget_status(args.trip):
            flag = "  << 초과" if s.over else ""
            print(f"{s.name:<8} 예산 {fmt_won(s.budget):>12} 지출 {fmt_won(s.spent):>12} "
                  f"잔액 {fmt_won(s.remaining):>12}{flag}")
        print(f"총합     예산 {fmt_won(t['total_budget']):>12} 지출 {fmt_won(svc.total_spent(args.trip)):>12}")
        for w in svc.budget_warnings(args.trip):
            print(w)
    elif c == "pack-add":
        print(f"준비물 추가: id={svc.add_packing_item(args.trip, args.name, args.qty)}")
    elif c == "pack-check":
        svc.set_packed(args.item, not args.uncheck)
        print("체크 해제 완료" if args.uncheck else "체크 완료")
    elif c == "pack-list":
        done, total = svc.packing_progress(args.trip)
        print(f"준비물 {done}/{total}")
        for it in svc.list_packing(args.trip):
            print(f"[{it['id']}] [{'x' if it['is_packed'] else ' '}] {it['name']} x{it['quantity']}")
    elif c == "export":
        text = svc.export_itinerary(args.trip)
        if args.out:
            with open(args.out, "w", encoding="utf-8") as f:
                f.write(text + "\n")
            print(f"저장 완료: {args.out}")
        else:
            print(text)


def main(argv: Optional[List[str]] = None) -> int:
    """CLI 진입 함수.

    인자: argv - 명령행 인자 리스트(None 이면 sys.argv 사용).
    반환: 종료 코드 (0 성공, 1 업무 규칙 오류).
    """
    # Windows 콘솔(cp949)에서도 한글/기호가 깨지지 않도록 출력 인코딩을 UTF-8 로 맞춘다.
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass
    args = build_parser().parse_args(argv)
    conn = connect(args.db)
    try:
        _run(args, TripService(conn))
        return 0
    except ValidationError as e:
        print(f"오류: {e}", file=sys.stderr)
        return 1
    finally:
        conn.close()
