"""샘플 데이터 시드 모듈.

목적: 처음 실행하는 사용자가 바로 기능을 체험할 수 있도록 예시 여행 1건을 넣는다.
역할: 제주 3박4일 여행, 장소, 일정, 예산, 지출(일부러 식비 초과), 준비물을 생성한다.
사용처: `seed` CLI 명령, 테스트.
"""
from .service import TripService
from .models import ValidationError

SAMPLE_NAME = "제주 가족여행"


def seed_sample(service: TripService) -> int:
    """샘플 여행을 만든다. 이미 있으면 새로 만들지 않고 기존 id 를 돌려준다.

    인자: service - TripService.
    반환: 샘플 여행 id.
    예외: ValidationError - 샘플 데이터가 규칙에 어긋날 때(정상 상황에서는 발생하지 않음).
    """
    # 중복 시드 방지: 같은 이름의 여행이 있으면 재사용한다.
    for t in service.list_trips():
        if t["name"] == SAMPLE_NAME:
            return t["id"]

    tid = service.create_trip(SAMPLE_NAME, "제주도", "2026-12-24", "2026-12-27", 1_000_000)
    airport = service.add_place(tid, "제주공항", "제주시 특별자치도")
    hallasan = service.add_place(tid, "한라산 어리목", "제주시 해안동")
    market = service.add_place(tid, "동문시장", "제주시 일도1동")
    seongsan = service.add_place(tid, "성산일출봉", "서귀포시 성산읍")
    cafe = service.add_place(tid, "협재 해변 카페", "제주시 한림읍")

    # 일정: travel_minutes 는 '직전 일정 장소에서 이 장소까지' 이동 시간
    service.add_activity(tid, "2026-12-24", "10:00", "11:00", "제주 도착", airport)
    service.add_activity(tid, "2026-12-24", "12:00", "13:30", "동문시장 점심", market, 30)
    service.add_activity(tid, "2026-12-25", "09:00", "13:00", "한라산 등반", hallasan, 40)
    service.add_activity(tid, "2026-12-25", "14:30", "16:00", "협재 카페", cafe, 50)
    service.add_activity(tid, "2026-12-26", "08:30", "11:00", "성산일출봉", seongsan, 60)
    service.add_activity(tid, "2026-12-27", "15:00", "16:00", "귀국편 탑승", airport, 45)

    # 예산과 지출 (식비는 일부러 초과시켜 경고 기능을 보여 준다)
    service.set_budget(tid, "FOOD", 200_000)
    service.set_budget(tid, "LODGING", 400_000)
    service.set_budget(tid, "TRANSPORT", 250_000)
    service.add_expense(tid, "LODGING", 380_000, "2026-12-24", "숙소 3박")
    service.add_expense(tid, "TRANSPORT", 120_000, "2026-12-24", "렌터카")
    service.add_expense(tid, "FOOD", 120_000, "2026-12-24", "흑돼지 저녁")
    service.add_expense(tid, "FOOD", 110_000, "2026-12-25", "해산물 점심")

    for name, qty in [("여권/신분증", 1), ("보조배터리", 2), ("등산화", 1), ("방한 점퍼", 4)]:
        service.add_packing_item(tid, name, qty)
    service.set_packed(service.list_packing(tid)[0]["id"], True)
    return tid
