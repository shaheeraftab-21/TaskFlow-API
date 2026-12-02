from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Task, User
from ..schemas import Priority, Status, TaskCreate, TaskOut, TaskPage, TaskStats, TaskUpdate
from ..security import get_current_user

router = APIRouter(prefix="/tasks", tags=["Tasks"])


def get_owned_task(task_id: int, db: Session, user: User) -> Task:
    task = db.scalar(select(Task).where(Task.id == task_id, Task.owner_id == user.id))
    if not task:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Task not found")
    return task


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(data: TaskCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    task = Task(**data.model_dump(), owner_id=user.id)
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.get("", response_model=TaskPage)
def list_tasks(
    status_: Status | None = Query(None, alias="status"),
    priority: Priority | None = None,
    q: str | None = Query(None, description="Search in title/description"),
    sort: Literal["created_at", "due_date", "priority"] = "created_at",
    order: Literal["asc", "desc"] = "desc",
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = select(Task).where(Task.owner_id == user.id)
    if status_:
        stmt = stmt.where(Task.status == status_)
    if priority:
        stmt = stmt.where(Task.priority == priority)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(Task.title.ilike(like) | Task.description.ilike(like))
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    column = getattr(Task, sort)
    stmt = stmt.order_by(column.asc() if order == "asc" else column.desc(), Task.id)
    items = db.scalars(stmt.offset((page - 1) * size).limit(size)).all()
    return TaskPage(items=items, total=total, page=page, size=size)


@router.get("/stats", response_model=TaskStats)
def stats(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    def group(col):
        rows = db.execute(
            select(col, func.count()).where(Task.owner_id == user.id).group_by(col)
        ).all()
        return {k: v for k, v in rows}

    by_status = group(Task.status)
    overdue = db.scalar(
        select(func.count()).where(
            Task.owner_id == user.id, Task.status != "done", Task.due_date < date.today()
        )
    )
    return TaskStats(
        total=sum(by_status.values()),
        by_status=by_status,
        by_priority=group(Task.priority),
        overdue=overdue or 0,
    )


@router.get("/{task_id}", response_model=TaskOut)
def get_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return get_owned_task(task_id, db, user)


@router.patch("/{task_id}", response_model=TaskOut)
def update_task(
    task_id: int, data: TaskUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    task = get_owned_task(task_id, db, user)
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(task, key, value)
    db.commit()
    db.refresh(task)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    db.delete(get_owned_task(task_id, db, user))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
