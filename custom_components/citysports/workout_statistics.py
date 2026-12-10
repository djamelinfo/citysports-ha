"""Persistent aggregates of observed completed workouts, independent of HA."""
from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from datetime import date, datetime, timedelta
from math import isfinite


def _nonnegative(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value) and value >= 0 else 0


@dataclass(frozen=True)
class Totals:
    """Native metres, seconds, steps and tenths of a reported kilocalorie."""
    distance: float = 0
    duration: int = 0
    steps: int = 0
    calories_tenths: int = 0
    workouts: int = 0

    @property
    def calories(self):
        return self.calories_tenths / 10

    @classmethod
    def from_summary(cls, summary):
        return cls(
            round(_nonnegative(summary.distance), 3),
            int(_nonnegative(summary.duration)),
            int(_nonnegative(summary.steps)),
            round(_nonnegative(summary.calories) * 10),
            1,
        )

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict) or set(data) != {field.name for field in fields(cls)}:
            raise ValueError("Invalid stored aggregate fields")
        value = cls(**data)
        for field in fields(cls):
            number = getattr(value, field.name)
            if isinstance(number, bool) or not isinstance(number, (int, float)) or not isfinite(number) or number < 0:
                raise ValueError(f"Invalid stored aggregate: {field.name}")
            if field.name != "distance" and not isinstance(number, int):
                raise ValueError(f"Invalid stored integer aggregate: {field.name}")
        return value

    def __add__(self, other):
        return Totals(round(self.distance + other.distance, 3), self.duration + other.duration,
                      self.steps + other.steps, self.calories_tenths + other.calories_tenths,
                      self.workouts + other.workouts)

    def __sub__(self, other):
        return Totals(round(self.distance - other.distance, 3), self.duration - other.duration,
                      self.steps - other.steps, self.calories_tenths - other.calories_tenths,
                      self.workouts - other.workouts)

    def maximum(self, other):
        """A repeated summary can add final counters, but never subtract progress."""
        return Totals(*(max(getattr(self, field.name), getattr(other, field.name)) for field in fields(self)))


class WorkoutStatistics:
    """One aggregate per local completion day; no personal workout history log."""

    def __init__(self, days=None, last_completed_at=None, last_day=None, last_contribution=None):
        self.days = dict(days or {})
        self.last_completed_at = last_completed_at
        self.last_day = last_day
        self.last_contribution = last_contribution
        self._total = sum(self.days.values(), Totals())
        self._today = None
        self._periods = {"daily": Totals(), "weekly": Totals(), "monthly": Totals()}

    @property
    def total(self):
        return self._total

    def _sum_days(self, start, end):
        return sum((self.days.get(start + timedelta(days=offset), Totals())
                    for offset in range((end - start).days + 1)), Totals())

    def refresh(self, today, *, force=False):
        """Recalculate calendar windows using HA's configured local date."""
        if self._today == today and not force:
            return False
        self._today = today
        self._periods = {
            "daily": self.days.get(today, Totals()),
            "weekly": self._sum_days(today - timedelta(days=today.weekday()), today),
            "monthly": self._sum_days(today.replace(day=1), today),
        }
        return True

    def get(self, period):
        return self.total if period == "total" else self._periods[period]

    def record(self, summary, completed_day, today):
        """Add a completed workout once; revise late counters on its original day."""
        self.refresh(today)
        if summary is None or not _nonnegative(summary.duration):
            return False
        contribution = Totals.from_summary(summary)
        if summary.completed_at == self.last_completed_at:
            completed_day = self.last_day
            contribution = self.last_contribution.maximum(contribution)
            delta = contribution - self.last_contribution
        else:
            delta = contribution
        if delta == Totals():
            return False
        self.days[completed_day] = self.days.get(completed_day, Totals()) + delta
        self._total += delta
        self.last_completed_at = summary.completed_at
        self.last_day = completed_day
        self.last_contribution = contribution
        self.refresh(today, force=True)
        return True

    def as_dict(self):
        return {
            "days": {day.isoformat(): asdict(total) for day, total in self.days.items()},
            "last_completed_at": self.last_completed_at.isoformat() if self.last_completed_at else None,
            "last_day": self.last_day.isoformat() if self.last_day else None,
            "last_contribution": asdict(self.last_contribution) if self.last_contribution else None,
        }

    @classmethod
    def from_dict(cls, data):
        if data is None:
            return cls()
        days = {date.fromisoformat(day): Totals.from_dict(total) for day, total in data["days"].items()}
        last = data["last_completed_at"]
        last_day = data["last_day"]
        contribution = data["last_contribution"]
        if last is None and last_day is None and contribution is None:
            if days:
                raise ValueError("Stored workout aggregates have no last contribution")
            return cls()
        if last is None or last_day is None or contribution is None:
            raise ValueError("Incomplete stored workout contribution")
        last = datetime.fromisoformat(last)
        last_day = date.fromisoformat(last_day)
        contribution = Totals.from_dict(contribution)
        if last.tzinfo is None or last_day not in days or contribution.workouts != 1:
            raise ValueError("Invalid stored workout contribution")
        if days[last_day].maximum(contribution) != days[last_day]:
            raise ValueError("Stored contribution exceeds its daily aggregate")
        return cls(days, last, last_day, contribution)
