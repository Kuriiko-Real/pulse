"""Leerer Übergang — der Inhalt zog auf 0103_archiv_einlieferer um.

Diese Datei liegt noch auf dem gemeinsamen Dev-Stack (tar-Sync löscht
nicht) und bildete dort einen zweiten Alembic-Head, seit Michael die
Migration als 0103 hinter 0102_attachment_thumb_size umbenannt hat
(a02018c). Der Stummel behält die alte Revisions-ID bei und tut nichts —
die Spalte kommt in der jetzigen 0103, die beide Zweige vereint.

Revision ID: 0102_archiv_einlieferer
Revises: 0101_zustellstand
Create Date: 2026-10-20 20:00:00.000000+00:00
"""

from collections.abc import Sequence

revision: str = "0102_archiv_einlieferer"
down_revision: str | None = "0101_zustellstand"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Die Spalte setzt die jetzige 0103_archiv_einlieferer (Merge-Vater).
    return


def downgrade() -> None:
    return
