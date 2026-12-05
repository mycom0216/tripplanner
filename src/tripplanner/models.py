"""도메인 모델 모듈.

목적: 서비스 계층이 주고받는 값 객체와 예외를 정의한다.
역할: ValidationError(업무 규칙 위반), Conflict(일정 충돌), BudgetStatus(예산 현황).
사용처: service.py, cli.py, tests.
"""
from dataclasses import dataclass


class ValidationError(Exception):
    """입력값 또는 업무 규칙 위반을 나타내는 예외 (CLI가 메시지만 출력한다)."""


@dataclass(frozen=True)
class Conflict:
    """두 일정 사이의 시간/이동시간 충돌 정보.

    필드: first_id/second_id - 일정 id(시간순 앞/뒤), message - 사람이 읽는 설명.
    """
    first_id: int
    second_id: int
    message: str


@dataclass(frozen=True)
class BudgetStatus:
    """카테고리 하나의 예산 현황.

    필드: code/name - 카테고리, budget - 예산, spent - 지출 합계.
    """
    code: str
    name: str
    budget: int
    spent: int

    @property
    # 남은 금액의 부호를 보존한다. 음수면 초과액의 크기까지 알 수 있고, 예산이 정확히 소진되어 0인 상태와도 구분된다.
    def remaining(self) -> int:
        """남은 예산 (budget - spent). 음수면 초과."""
        return self.budget - self.spent

    @property
    def over(self) -> bool:
        """지출이 예산을 넘었는지. 예산이 0(미설정)이고 지출만 있어도 초과로 본다."""
        return self.spent > self.budget
