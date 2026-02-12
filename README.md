# 무초 마스 골드 스크래치 이벤트 로직

요청한 이벤트 조건(등수별 최대 당첨 인원 고정, 이름/전화번호 수집)을 바로 적용할 수 있도록 **파이썬 기반 추첨 서비스 로직**을 구현했습니다.

## 핵심 요구사항 반영

- QR 유입 참여자가 `이름 + 전화번호`를 입력하면 즉시 추첨됩니다.
- 당첨 결과는 등수별 정해진 인원만 배정됩니다.
  - 1등: 2명
  - 2등: 3명
  - 3등: 50명
  - 4등: 5,993명
- 만약 1등이 이미 2명 배정되었다면, 그 이후 참여자는 1등에 절대 당첨되지 않습니다.
- 동일 전화번호로 재참여 시 중복 배정 없이 기존 결과를 그대로 반환합니다.
- 관리자 입장에서 참여자(이름/전화번호/당첨결과) 목록을 조회할 수 있습니다.

## 파일 구성

- `src/event_lottery.py`
  - SQLite 기반 이벤트 추첨 핵심 서비스 (`ScratchLotteryService`)
- `tests/test_event_lottery.py`
  - 등수별 인원 초과 방지 및 중복 참여 방지 테스트

## 사용 예시

```python
from src.event_lottery import ScratchLotteryService

service = ScratchLotteryService("event.db")

result = service.register_and_draw(name="김참여", phone="010-1111-2222")
print(result)
# {
#   'participant_id': 1,
#   'name': '김참여',
#   'phone': '010-1111-2222',
#   'rank': 4,
#   'prize_name': 'CU 상품권',
#   'drawn_at': '2026-...Z',
#   'is_new_entry': True
# }

admin_rows = service.get_admin_participants(limit=20)
print(admin_rows)

rank_status = service.get_rank_status()
print(rank_status)
```

## 실제 운영 연결 가이드

1. 넥텍 QR 코드 랜딩 페이지(웹폼)에서 `name`, `phone` 수집
2. 백엔드 API에서 `register_and_draw(name, phone)` 호출
3. 프론트에서 스크래치 UI 완료 시 당첨 등수/상품 노출
4. 관리자 페이지에서 `get_admin_participants()`를 사용해 개인정보+결과 조회

> 이 저장소는 추첨 핵심 로직 중심입니다. 실제 서비스에서는 전화번호 포맷 검증, 개인정보 암호화/마스킹, 약관 동의, 운영 로그를 추가하세요.
