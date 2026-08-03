from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from math import atan2, degrees, hypot
from time import monotonic


class Gesture(str, Enum):
    NONE = "none"
    POINT = "point"
    PINCH = "pinch"
    OPEN_HAND = "open_hand"
    SWIPE_LEFT = "swipe_left"
    SWIPE_RIGHT = "swipe_right"
    TWO_HANDS = "two_hands"


@dataclass(frozen=True)
class HandState:
    center: tuple[float, float]
    index_tip: tuple[float, float]
    thumb_tip: tuple[float, float]
    pinch_distance: float
    rotation_deg: float
    open_score: int


@dataclass(frozen=True)
class GestureFrame:
    gesture: Gesture
    hands: list[HandState]
    timestamp: float


def _point(landmarks, index: int) -> tuple[float, float]:
    landmark = landmarks[index]
    return float(landmark.x), float(landmark.y)


def _dist(a: tuple[float, float], b: tuple[float, float]) -> float:
    return hypot(a[0] - b[0], a[1] - b[1])


def _finger_is_open(landmarks, tip: int, pip: int) -> bool:
    return landmarks[tip].y < landmarks[pip].y


def hand_state(landmarks) -> HandState:
    wrist = _point(landmarks, 0)
    thumb = _point(landmarks, 4)
    index = _point(landmarks, 8)
    middle = _point(landmarks, 12)
    ring = _point(landmarks, 16)
    pinky = _point(landmarks, 20)

    xs = [float(point.x) for point in landmarks]
    ys = [float(point.y) for point in landmarks]
    open_score = sum(
        [
            _finger_is_open(landmarks, 8, 6),
            _finger_is_open(landmarks, 12, 10),
            _finger_is_open(landmarks, 16, 14),
            _finger_is_open(landmarks, 20, 18),
        ]
    )

    rotation = degrees(atan2(index[1] - wrist[1], index[0] - wrist[0]))
    spread = max(_dist(index, pinky), _dist(thumb, pinky), _dist(index, ring), _dist(index, middle))

    return HandState(
        center=(sum(xs) / len(xs), sum(ys) / len(ys)),
        index_tip=index,
        thumb_tip=thumb,
        pinch_distance=_dist(thumb, index),
        rotation_deg=rotation,
        open_score=max(open_score, int(spread > 0.22)),
    )


class GestureRecognizer:
    def __init__(self) -> None:
        self._last_center: tuple[float, float] | None = None
        self._last_time = monotonic()
        self._cooldown_until = 0.0

    def recognize(self, multi_hand_landmarks) -> GestureFrame:
        now = monotonic()
        hands = [hand_state(_landmarks(hand)) for hand in multi_hand_landmarks or []]

        if len(hands) >= 2:
            return GestureFrame(Gesture.TWO_HANDS, hands, now)

        if not hands:
            self._last_center = None
            return GestureFrame(Gesture.NONE, [], now)

        hand = hands[0]
        gesture = Gesture.NONE

        if hand.open_score >= 4:
            gesture = Gesture.OPEN_HAND
        elif hand.pinch_distance < 0.055:
            gesture = Gesture.PINCH
        elif hand.open_score <= 2:
            gesture = Gesture.POINT

        if self._last_center is not None and now >= self._cooldown_until:
            elapsed = max(now - self._last_time, 0.001)
            velocity_x = (hand.center[0] - self._last_center[0]) / elapsed
            if velocity_x < -1.15:
                gesture = Gesture.SWIPE_LEFT
                self._cooldown_until = now + 0.7
            elif velocity_x > 1.15:
                gesture = Gesture.SWIPE_RIGHT
                self._cooldown_until = now + 0.7

        self._last_center = hand.center
        self._last_time = now
        return GestureFrame(gesture, hands, now)


def _landmarks(hand):
    return getattr(hand, "landmark", hand)
