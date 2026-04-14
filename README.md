# 🐦 Flappy Bird – Hand Gesture Control

Điều khiển chim Flappy Bird bằng cử chỉ tay qua webcam!  
Tích hợp **OpenCV + MediaPipe** vào game Python gốc của LeonMarqs.

---

## Cử chỉ điều khiển

| Cử chỉ | Tác dụng |
|---------|----------|
| ✊ Nắm tay (Fist) | Chim **bay lên** |
| ☝ Chỉ 1 ngón (Point) | Chim **bay lên** |
| 🖐 Mở tay (Open) | Chim **rơi** bình thường |

> Cơ chế: **Rising edge** – chim chỉ bay lên khi bạn *chuyển* từ mở tay → nắm/chỉ.  
> Giữ nguyên tư thế sẽ không tạo bump liên tục.

---

## Cài đặt

```bash
# 1. Clone repo gốc (nếu chưa có)
git clone https://github.com/LeonMarqs/Flappy-bird-python.git
cd Flappy-bird-python

# 2. Cài thư viện
pip install pygame opencv-python mediapipe
```

---

## Chạy game

```bash
# Chế độ điều khiển bằng tay (cần webcam)
python flappy_hand_control.py

# Chế độ bàn phím (không cần webcam)
python flappy_hand_control.py --no-cam
```

---

## Kiến trúc kỹ thuật

```
┌─────────────────────────────────────────────────┐
│              flappy_hand_control.py              │
│                                                  │
│  ┌──────────────────┐    ┌──────────────────┐   │
│  │ HandGestureDetect│    │   Game Loop       │   │
│  │ (Thread riêng)   │    │   (Main thread)   │   │
│  │                  │    │                   │   │
│  │  OpenCV capture  │───▶│  consume_bump()   │   │
│  │  MediaPipe Hands │    │  draw_gesture_hud │   │
│  │  _classify()     │    │  Bird / Pipe /    │   │
│  │  Rising edge FSM │    │  Ground sprites   │   │
│  └──────────────────┘    └──────────────────┘   │
└─────────────────────────────────────────────────┘
```

### Cách nhận diện cử chỉ

MediaPipe trả về 21 landmarks của bàn tay.  
Mình so sánh tọa độ Y của **fingertip** vs **PIP joint** (khớp giữa):

```
Ngón duỗi thẳng: tip.y < pip.y  → extended = True
Ngón cụp:        tip.y > pip.y  → extended = False
```

| Tình huống | index | middle | ring | pinky | Gesture |
|-----------|-------|--------|------|-------|---------|
| 0 ngón duỗi | ✗ | ✗ | ✗ | ✗ | FIST |
| 1 ngón (index) | ✓ | ✗ | ✗ | ✗ | POINT |
| ≥2 ngón duỗi | ✓ | ✓ | … | … | OPEN |

### State machine tránh bump liên tục

```
OPEN ──(nắm/chỉ)──▶ FIST/POINT  →  phát ra BUMP EVENT
           ▲                │
           └──(mở tay)──────┘         (không bump nếu giữ nguyên)
```

---

## Tùy chỉnh

Mở `flappy_hand_control.py` và sửa các hằng số:

```python
SPEED      = 20      # tốc độ bay lên khi bump
GRAVITY    = 2.5     # trọng lực
GAME_SPEED = 15      # tốc độ ống di chuyển
PIPE_GAP   = 150     # khoảng hở giữa 2 ống
```

Để tăng/giảm độ nhạy camera:
```python
min_detection_confidence=0.6   # 0.3 = dễ phát hiện hơn
min_tracking_confidence=0.5    # 0.3 = tracking mềm hơn
```
