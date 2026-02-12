from __future__ import annotations

import random
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


@dataclass(frozen=True)
class PrizeTier:
    rank: int
    name: str
    winner_limit: int


DEFAULT_PRIZE_TIERS = [
    PrizeTier(rank=1, name="24K 3.75g (1돈)", winner_limit=2),
    PrizeTier(rank=2, name="24K 1.875g (반돈)", winner_limit=3),
    PrizeTier(rank=3, name="올리브영 3만원", winner_limit=50),
    PrizeTier(rank=4, name="CU 상품권", winner_limit=5993),
]


class ScratchLotteryService:
    """이벤트 참여자 등록 + 등수 배정을 처리하는 서비스.

    핵심 보장:
    - 등수별 당첨 인원은 winner_limit을 절대 초과하지 않는다.
    - 동일 전화번호는 중복 참여할 수 없다(최초 결과 재반환).
    """

    def __init__(self, db_path: str | Path, rng: Optional[random.Random] = None):
        self.db_path = str(db_path)
        self.rng = rng or random.Random()
        self._init_db()
        self._seed_prize_tiers()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS prize_tiers (
                    rank INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    winner_limit INTEGER NOT NULL CHECK (winner_limit >= 0)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS participants (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    phone TEXT NOT NULL UNIQUE,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS draw_results (
                    participant_id INTEGER PRIMARY KEY,
                    rank INTEGER NOT NULL,
                    prize_name TEXT NOT NULL,
                    drawn_at TEXT NOT NULL,
                    FOREIGN KEY (participant_id) REFERENCES participants(id),
                    FOREIGN KEY (rank) REFERENCES prize_tiers(rank)
                )
                """
            )

    def _seed_prize_tiers(self) -> None:
        with self._connect() as conn:
            existing_count = conn.execute("SELECT COUNT(*) AS c FROM prize_tiers").fetchone()["c"]
            if existing_count > 0:
                return
            conn.executemany(
                "INSERT INTO prize_tiers(rank, name, winner_limit) VALUES (?, ?, ?)",
                [(tier.rank, tier.name, tier.winner_limit) for tier in DEFAULT_PRIZE_TIERS],
            )

    def _remaining_slots(self, conn: sqlite3.Connection) -> list[sqlite3.Row]:
        return conn.execute(
            """
            SELECT
                t.rank,
                t.name,
                t.winner_limit,
                t.winner_limit - COUNT(r.participant_id) AS remaining
            FROM prize_tiers t
            LEFT JOIN draw_results r ON r.rank = t.rank
            GROUP BY t.rank, t.name, t.winner_limit
            HAVING remaining > 0
            ORDER BY t.rank ASC
            """
        ).fetchall()

    def register_and_draw(self, name: str, phone: str) -> dict:
        if not name.strip() or not phone.strip():
            raise ValueError("name과 phone은 필수입니다.")

        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")

            # 이미 참여했다면 기존 결과 반환
            existing = conn.execute(
                """
                SELECT p.id, p.name, p.phone, d.rank, d.prize_name, d.drawn_at
                FROM participants p
                JOIN draw_results d ON d.participant_id = p.id
                WHERE p.phone = ?
                """,
                (phone,),
            ).fetchone()
            if existing:
                return {
                    "participant_id": existing["id"],
                    "name": existing["name"],
                    "phone": existing["phone"],
                    "rank": existing["rank"],
                    "prize_name": existing["prize_name"],
                    "drawn_at": existing["drawn_at"],
                    "is_new_entry": False,
                }

            now = datetime.now(timezone.utc).isoformat()
            cur = conn.execute(
                "INSERT INTO participants(name, phone, created_at) VALUES (?, ?, ?)",
                (name.strip(), phone.strip(), now),
            )
            participant_id = cur.lastrowid

            tiers = self._remaining_slots(conn)
            if not tiers:
                raise RuntimeError("이벤트 당첨 가능한 수량이 모두 소진되었습니다.")

            # 남은 수량 비율로 랜덤 뽑기: 남은 자리가 많은 등수가 더 자주 배정됨
            population = [dict(row) for row in tiers]
            selected = self.rng.choices(
                population=population,
                weights=[tier["remaining"] for tier in population],
                k=1,
            )[0]

            conn.execute(
                """
                INSERT INTO draw_results(participant_id, rank, prize_name, drawn_at)
                VALUES (?, ?, ?, ?)
                """,
                (participant_id, selected["rank"], selected["name"], now),
            )
            conn.commit()

            return {
                "participant_id": participant_id,
                "name": name.strip(),
                "phone": phone.strip(),
                "rank": selected["rank"],
                "prize_name": selected["name"],
                "drawn_at": now,
                "is_new_entry": True,
            }

    def get_admin_participants(self, limit: int = 100) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT p.id, p.name, p.phone, d.rank, d.prize_name, d.drawn_at
                FROM participants p
                JOIN draw_results d ON d.participant_id = p.id
                ORDER BY p.id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_rank_status(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT
                    t.rank,
                    t.name,
                    t.winner_limit,
                    COUNT(r.participant_id) AS awarded,
                    t.winner_limit - COUNT(r.participant_id) AS remaining
                FROM prize_tiers t
                LEFT JOIN draw_results r ON r.rank = t.rank
                GROUP BY t.rank, t.name, t.winner_limit
                ORDER BY t.rank ASC
                """
            ).fetchall()
            return [dict(r) for r in rows]
