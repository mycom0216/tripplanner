# tripplanner

여행 일정과 예산을 관리하는 Python CLI 도구. 일자별 일정(장소·시간)을 저장할 때 **이동 시간까지 고려해 겹침을 검증**하고, 카테고리별 지출이 예산을 넘으면 **경고**하며, 준비물 체크리스트와 **텍스트 일정표 출력**을 제공한다. 표준 라이브러리만 사용하며 데이터는 SQLite 파일에 저장된다.

## 설치 / 실행

Python 3.10+ 만 있으면 된다 (추가 설치 없음).

```bash
python main.py init                 # DB 생성 (data/tripplanner.db)
python main.py seed                 # 샘플 여행 추가
# 또는 패키지로 실행 (src 를 경로에 포함)
# PYTHONPATH=src python -m tripplanner trip-list
python -m unittest discover -s tests
```

`--db <경로>` 옵션으로 DB 파일 위치를 바꿀 수 있다.

## 명령어

| 명령 | 설명 |
|------|------|
| `init` / `seed` / `category-list` | DB 준비, 샘플 데이터, 카테고리 코드 |
| `trip-add 이름 목적지 시작 종료 [--budget N]` / `trip-list` | 여행 생성/목록 |
| `place-add 여행 이름 [--address --memo]` / `place-list 여행` | 장소 |
| `act-add 여행 날짜 시작 종료 제목 [--place --travel --memo]` / `act-list 여행 [--date]` / `act-del 일정` | 일정 |
| `check 여행 [--date]` | 일정 충돌 재검사 |
| `budget-set 여행 카테고리 금액` / `expense-add 여행 카테고리 금액 날짜 [--desc]` / `expense-list 여행` / `budget-report 여행` | 예산·지출 |
| `pack-add 여행 이름 [--qty]` / `pack-check 항목 [--uncheck]` / `pack-list 여행` | 준비물 |
| `export 여행 [--out 파일]` | 일정표 텍스트 출력 |

## 실행 예시 (실제 출력)

```
$ python main.py act-list 1 --date 2026-12-25
[3] 2026-12-25 09:00-13:00 한라산 등반 @한라산 어리목 (이동 40분)
[4] 2026-12-25 14:30-16:00 협재 카페 @협재 해변 카페 (이동 50분)

$ python main.py act-add 1 2026-12-25 13:10 14:00 점심 --travel 30
오류: 일정 충돌: '한라산 등반' 종료(13:00) 후 '점심' 시작(13:10)까지 10분뿐인데 이동에 30분이 필요합니다. / '점심' 종료(14:00) 후 '협재 카페' 시작(14:30)까지 30분뿐인데 이동에 50분이 필요합니다.

$ python main.py expense-add 1 FOOD 50000 2026-12-26 --desc 저녁
지출 기록: id=5
[경고] 식비 예산 초과: 예산 200,000원, 지출 280,000원 (80,000원 초과)

$ python main.py budget-report 1
식비       예산     200,000원 지출     280,000원 잔액     -80,000원  << 초과
교통       예산     250,000원 지출     120,000원 잔액     130,000원
숙박       예산     400,000원 지출     380,000원 잔액      20,000원
총합     예산   1,000,000원 지출     780,000원
[경고] 식비 예산 초과: 예산 200,000원, 지출 280,000원 (80,000원 초과)

$ python main.py export 1
=== 제주 가족여행 (제주도) ===
기간: 2026-12-24 ~ 2026-12-27  총예산: 1,000,000원

[Day 1] 2026-12-24 (목)
  10:00-11:00 제주 도착 @ 제주공항
  12:00-13:30 동문시장 점심 @ 동문시장 [이동 30분]
...
```

## 폴더 구조

```
tripplanner/
├── main.py                  # 실행 진입점
├── src/tripplanner/
│   ├── cli.py               # argparse 명령
│   ├── service.py           # 업무 규칙 (충돌 검증, 예산 경고, 출력)
│   ├── models.py            # 예외/값 객체
│   ├── seed.py              # 샘플 데이터
│   └── db/                  # connection.py, schema.sql
├── tests/test_service.py    # 단위 테스트 27개
├── data/                    # SQLite DB 위치 (git 제외)
└── docs/                    # 설계 문서
```

## 문서

1. [요구사항 분석서](docs/01-요구사항분석서.md)
2. [요구사항 명세서](docs/02-요구사항명세서.md)
3. [데이터 정의서](docs/03-데이터정의서.md)
4. [순서도](docs/04-순서도.md)
5. [포트폴리오](docs/05-포트폴리오.md)

## 라이선스

MIT
