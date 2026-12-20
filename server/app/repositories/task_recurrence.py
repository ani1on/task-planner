from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models.task_recurrence import TaskRecurrence
from .base import BaseRepository


class TaskRecurrenceRepository(BaseRepository[TaskRecurrence]):
    def __init__(self, db: Session) -> None:
        super().__init__(db, TaskRecurrence)

    def get_for_task(
        self,
        task_id: int,
        *,
        for_update: bool = False,
    ) -> TaskRecurrence | None:
        statement = select(TaskRecurrence).where(
            TaskRecurrence.task_id == task_id,
        )

        if for_update:
            statement = statement.with_for_update()
        return self.db.scalar(statement)
