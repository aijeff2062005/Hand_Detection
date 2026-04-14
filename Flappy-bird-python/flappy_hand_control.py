"""
Flappy Bird - Hand Gesture Control
===================================
Điều khiển chim bằng cử chỉ tay qua webcam!

Cử chỉ:
  ✊  Nắm tay  → Chim bay lên (bump)
  🖐  Mở tay   → Chim rơi bình thường
  ☝  Chỉ 1 ngón → Chim bay lên (bump)

Cài đặt:
  pip install opencv-python mediapipe pygame

Chạy:
  python flappy_hand_control.py
  python flappy_hand_control.py --no-cam   (dùng Space thay webcam)
"""

import pygame, random, time, sys, threading, argparse
from pygame.locals import *

# ─── Parse args ──────────────────────────────────────────────
parser = argparse.ArgumentParser()
parser.add_argument("--no-cam", action="store_true", help="Tắt webcam, dùng Space/Up để chơi")
args = parser.parse_args()
USE_CAMERA = not args.no_cam

# ─── Try import OpenCV + MediaPipe ───────────────────────────
if USE_CAMERA:
    try:
        import cv2
        import mediapipe as mp
    except ImportError:
        print("[!] Thiếu thư viện. Chạy: pip install opencv-python mediapipe")
        print("[!] Chuyển sang chế độ không có webcam (--no-cam)")
        USE_CAMERA = False

# ═══════════════════════════════════════════════════════════════
#  HAND GESTURE DETECTOR
# ═══════════════════════════════════════════════════════════════

class HandGestureDetector:
    """
    Nhận diện cử chỉ tay bằng OpenCV + MediaPipe Hands.

    Gesture được phát hiện:
      - FIST  (nắm tay)   → bump
      - POINT (1 ngón)    → bump
      - OPEN  (mở tay)    → không làm gì
    """

    GESTURE_OPEN  = "OPEN"
    GESTURE_FIST  = "FIST"
    GESTURE_POINT = "POINT"

    def __init__(self):
        self.mp_hands    = mp.solutions.hands
        self.mp_draw     = mp.solutions.drawing_utils
        self.hands       = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,
            min_detection_confidence=0.6,
            min_tracking_confidence=0.5,
        )
        self.cap         = cv2.VideoCapture(0)
        self.gesture     = self.GESTURE_OPEN
        self.frame       = None
        self.running     = True
        self._lock       = threading.Lock()
        self._bump_flag  = False            # set True khi gesture mới kích hoạt bump

        # State machine: tránh bump liên tục khi giữ nguyên tư thế
        self._last_gesture = self.GESTURE_OPEN

        # Thread riêng để đọc webcam không block game loop
        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()

    # ── Internal capture loop ──────────────────────────────────
    def _capture_loop(self):
        while self.running:
            ok, frame = self.cap.read()
            if not ok:
                continue

            frame = cv2.flip(frame, 1)                  # mirror
            rgb   = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = self.hands.process(rgb)

            gesture = self.GESTURE_OPEN
            if result.multi_hand_landmarks:
                lm = result.multi_hand_landmarks[0]
                gesture = self._classify(lm)

                # Vẽ landmarks lên frame
                self.mp_draw.draw_landmarks(
                    frame, lm, self.mp_hands.HAND_CONNECTIONS,
                    self.mp_draw.DrawingSpec(color=(0,200,100), thickness=2, circle_radius=3),
                    self.mp_draw.DrawingSpec(color=(255,255,255), thickness=1),
                )

            # Vẽ UI overlay
            self._draw_overlay(frame, gesture)

            with self._lock:
                self.frame = frame.copy()
                # Phát hiện RISING EDGE: gesture chuyển từ OPEN → FIST/POINT
                if gesture != self.GESTURE_OPEN and self._last_gesture == self.GESTURE_OPEN:
                    self._bump_flag = True
                self._last_gesture = gesture
                self.gesture = gesture

    def _classify(self, landmarks) -> str:
        """
        Phân loại tư thế tay dựa trên trạng thái các ngón.

        Dùng so sánh tọa độ Y của tip vs pip (khớp gần hơn):
          - Ngón duỗi thẳng: tip.y < pip.y  (trong hệ tọa độ ảnh, y tăng xuống)
          - Ngón cụp:        tip.y > pip.y
        """
        lm = landmarks.landmark
        L  = self.mp_hands.HandLandmark

        def extended(tip, pip):
            return lm[tip].y < lm[pip].y

        index_ext  = extended(L.INDEX_FINGER_TIP,  L.INDEX_FINGER_PIP)
        middle_ext = extended(L.MIDDLE_FINGER_TIP, L.MIDDLE_FINGER_PIP)
        ring_ext   = extended(L.RING_FINGER_TIP,   L.RING_FINGER_PIP)
        pinky_ext  = extended(L.PINKY_TIP,         L.PINKY_PIP)

        fingers_up = sum([index_ext, middle_ext, ring_ext, pinky_ext])

        if fingers_up == 0:
            return self.GESTURE_FIST
        if fingers_up == 1 and index_ext:
            return self.GESTURE_POINT
        return self.GESTURE_OPEN

    def _draw_overlay(self, frame, gesture):
        """Vẽ thông tin gesture lên cửa sổ webcam."""
        h, w = frame.shape[:2]

        # Màu nền theo gesture
        color_map = {
            self.GESTURE_FIST:  (0, 180, 60),
            self.GESTURE_POINT: (0, 140, 220),
            self.GESTURE_OPEN:  (40, 40, 40),
        }
        icon_map = {
            self.GESTURE_FIST:  "FIST  ✊  -> FLAP!",
            self.GESTURE_POINT: "POINT ☝  -> FLAP!",
            self.GESTURE_OPEN:  "OPEN  🖐  -> falling...",
        }
        color = color_map.get(gesture, (40,40,40))

        cv2.rectangle(frame, (0, 0), (w, 50), color, -1)
        cv2.putText(frame, icon_map.get(gesture, ""), (10, 33),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255,255,255), 2)

        # Hướng dẫn nhỏ góc dưới
        guide = [
            "Nắm tay  -> Flap",
            "1 ngón   -> Flap",
            "Mở tay   -> Rơi",
        ]
        for i, txt in enumerate(guide):
            cv2.putText(frame, txt, (10, h - 10 - i*20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200,200,200), 1)

    # ── Public API ─────────────────────────────────────────────
    def consume_bump(self) -> bool:
        """Trả True nếu có bump event mới, đồng thời reset flag."""
        with self._lock:
            val = self._bump_flag
            self._bump_flag = False
        return val

    def get_frame(self):
        with self._lock:
            return self.frame.copy() if self.frame is not None else None

    def current_gesture(self) -> str:
        with self._lock:
            return self.gesture

    def stop(self):
        self.running = False
        self.cap.release()


# ═══════════════════════════════════════════════════════════════
#  GAME CONSTANTS
# ═══════════════════════════════════════════════════════════════

SCREEN_W   = 400
SCREEN_H   = 600
SPEED      = 20
GRAVITY    = 2.5
GAME_SPEED = 15

GROUND_W   = 2 * SCREEN_W
GROUND_H   = 100

PIPE_W     = 80
PIPE_H     = 500
PIPE_GAP   = 150

ASSETS     = "assets/"

wing_sfx   = ASSETS + "audio/wing.wav"
hit_sfx    = ASSETS + "audio/hit.wav"

# ═══════════════════════════════════════════════════════════════
#  SPRITES  (giữ nguyên từ code gốc, thêm score tracking)
# ═══════════════════════════════════════════════════════════════

class Bird(pygame.sprite.Sprite):
    def __init__(self):
        super().__init__()
        self.images = [
            pygame.image.load(ASSETS + "sprites/bluebird-upflap.png").convert_alpha(),
            pygame.image.load(ASSETS + "sprites/bluebird-midflap.png").convert_alpha(),
            pygame.image.load(ASSETS + "sprites/bluebird-downflap.png").convert_alpha(),
        ]
        self.speed         = SPEED
        self.current_image = 0
        self.image         = self.images[0]
        self.mask          = pygame.mask.from_surface(self.image)
        self.rect          = self.image.get_rect()
        self.rect.x        = SCREEN_W // 6
        self.rect.y        = SCREEN_H // 2

    def update(self):
        self.current_image = (self.current_image + 1) % 3
        self.image         = self.images[self.current_image]
        self.speed        += GRAVITY
        self.rect.y       += self.speed

    def bump(self):
        self.speed = -SPEED

    def begin(self):
        self.current_image = (self.current_image + 1) % 3
        self.image         = self.images[self.current_image]


class Pipe(pygame.sprite.Sprite):
    def __init__(self, inverted, xpos, ysize):
        super().__init__()
        self.image = pygame.image.load(ASSETS + "sprites/pipe-green.png").convert_alpha()
        self.image = pygame.transform.scale(self.image, (PIPE_W, PIPE_H))
        self.rect  = self.image.get_rect()
        self.rect.x = xpos
        if inverted:
            self.image  = pygame.transform.flip(self.image, False, True)
            self.rect.y = -(PIPE_H - ysize)
        else:
            self.rect.y = SCREEN_H - ysize
        self.mask   = pygame.mask.from_surface(self.image)
        self.scored = False          # dùng để tính điểm

    def update(self):
        self.rect.x -= GAME_SPEED


class Ground(pygame.sprite.Sprite):
    def __init__(self, xpos):
        super().__init__()
        self.image = pygame.image.load(ASSETS + "sprites/base.png").convert_alpha()
        self.image = pygame.transform.scale(self.image, (GROUND_W, GROUND_H))
        self.mask  = pygame.mask.from_surface(self.image)
        self.rect  = self.image.get_rect()
        self.rect.x = xpos
        self.rect.y = SCREEN_H - GROUND_H

    def update(self):
        self.rect.x -= GAME_SPEED


# ═══════════════════════════════════════════════════════════════
#  HELPERS
# ═══════════════════════════════════════════════════════════════

def is_off_screen(sprite):
    return sprite.rect.right < 0

def get_random_pipes(xpos):
    size          = random.randint(100, 300)
    pipe          = Pipe(False, xpos, size)
    pipe_inverted = Pipe(True,  xpos, SCREEN_H - size - PIPE_GAP)
    return pipe, pipe_inverted

def load_digit_images():
    digits = {}
    for i in range(10):
        digits[i] = pygame.image.load(f"{ASSETS}sprites/{i}.png").convert_alpha()
    return digits

def draw_score(screen, score, digits):
    """Vẽ điểm số kiểu Flappy Bird gốc ở giữa màn hình."""
    score_str   = str(score)
    imgs        = [digits[int(c)] for c in score_str]
    total_w     = sum(img.get_width() for img in imgs) + 2 * (len(imgs) - 1)
    x           = (SCREEN_W - total_w) // 2
    for img in imgs:
        screen.blit(img, (x, 30))
        x += img.get_width() + 2

def draw_gesture_hud(screen, gesture, font):
    """Hiển thị gesture hiện tại góc trên trái game."""
    colors = {
        HandGestureDetector.GESTURE_FIST:  (80, 220, 80),
        HandGestureDetector.GESTURE_POINT: (80, 160, 255),
        HandGestureDetector.GESTURE_OPEN:  (220, 220, 220),
    }
    icons = {
        HandGestureDetector.GESTURE_FIST:  "FIST ✊",
        HandGestureDetector.GESTURE_POINT: "POINT ☝",
        HandGestureDetector.GESTURE_OPEN:  "OPEN 🖐",
    }
    color = colors.get(gesture, (200, 200, 200))
    txt   = icons.get(gesture, gesture)
    surf  = font.render(txt, True, color)
    screen.blit(surf, (8, 8))


# ═══════════════════════════════════════════════════════════════
#  MAIN
# ═══════════════════════════════════════════════════════════════

def main():
    pygame.mixer.init()
    pygame.init()

    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
    pygame.display.set_caption("Flappy Bird – Hand Control" if USE_CAMERA else "Flappy Bird")
    font_small = pygame.font.SysFont("Arial", 14, bold=True)
    font_big   = pygame.font.SysFont("Arial", 32, bold=True)

    BACKGROUND   = pygame.transform.scale(
        pygame.image.load(ASSETS + "sprites/background-day.png"), (SCREEN_W, SCREEN_H)
    )
    BEGIN_IMAGE  = pygame.image.load(ASSETS + "sprites/message.png").convert_alpha()
    GAMEOVER_IMG = pygame.image.load(ASSETS + "sprites/gameover.png").convert_alpha()
    digits       = load_digit_images()

    # ── Khởi động hand detector ──────────────────────────────
    detector = HandGestureDetector() if USE_CAMERA else None
    if USE_CAMERA:
        print("[✓] Webcam đang chạy. Nắm tay hoặc chỉ 1 ngón để bay!")
        # Cửa sổ webcam riêng
        cv2.namedWindow("Hand Control", cv2.WINDOW_NORMAL)
        cv2.resizeWindow("Hand Control", 400, 300)

    def should_bump_from_camera():
        if detector:
            return detector.consume_bump()
        return False

    # ── Sprite groups ────────────────────────────────────────
    def reset_game():
        bird_group  = pygame.sprite.Group()
        bird        = Bird()
        bird_group.add(bird)

        ground_group = pygame.sprite.Group()
        for i in range(2):
            ground_group.add(Ground(GROUND_W * i))

        pipe_group = pygame.sprite.Group()
        for i in range(2):
            pipes = get_random_pipes(SCREEN_W * i + 800)
            pipe_group.add(pipes[0])
            pipe_group.add(pipes[1])

        return bird_group, bird, ground_group, pipe_group

    bird_group, bird, ground_group, pipe_group = reset_game()
    clock = pygame.time.Clock()
    score = 0

    # ── Helper: cập nhật cửa sổ webcam ──────────────────────
    def show_cam():
        if not USE_CAMERA or detector is None:
            return
        frame = detector.get_frame()
        if frame is not None:
            cv2.imshow("Hand Control", frame)
            cv2.waitKey(1)

    # ════════════════════════════════════════════════════════
    #  PHASE 1: Begin screen
    # ════════════════════════════════════════════════════════
    begin = True
    while begin:
        clock.tick(15)
        show_cam()

        bump = False
        for event in pygame.event.get():
            if event.type == QUIT:
                pygame.quit(); sys.exit()
            if event.type == KEYDOWN and event.key in (K_SPACE, K_UP):
                bump = True

        if should_bump_from_camera():
            bump = True

        if bump:
            bird.bump()
            try:
                pygame.mixer.music.load(wing_sfx)
                pygame.mixer.music.play()
            except Exception:
                pass
            begin = False

        screen.blit(BACKGROUND, (0, 0))
        screen.blit(BEGIN_IMAGE, (120, 150))

        # Hướng dẫn điều khiển
        if USE_CAMERA:
            hint = font_small.render("Nắm tay / 1 ngón → Bay lên", True, (255, 255, 255))
        else:
            hint = font_small.render("SPACE / UP → Bay lên", True, (255, 255, 255))
        screen.blit(hint, (SCREEN_W//2 - hint.get_width()//2, 420))

        if is_off_screen(ground_group.sprites()[0]):
            ground_group.remove(ground_group.sprites()[0])
            ground_group.add(Ground(GROUND_W - 20))

        bird.begin()
        ground_group.update()
        bird_group.draw(screen)
        ground_group.draw(screen)
        pygame.display.update()

    # ════════════════════════════════════════════════════════
    #  PHASE 2: Game loop
    # ════════════════════════════════════════════════════════
    while True:
        clock.tick(15)
        show_cam()

        bump = False
        for event in pygame.event.get():
            if event.type == QUIT:
                pygame.quit(); sys.exit()
            if event.type == KEYDOWN and event.key in (K_SPACE, K_UP):
                bump = True

        if should_bump_from_camera():
            bump = True

        if bump:
            bird.bump()
            try:
                pygame.mixer.music.load(wing_sfx)
                pygame.mixer.music.play()
            except Exception:
                pass

        # ── Update sprites ───────────────────────────────────
        screen.blit(BACKGROUND, (0, 0))

        if is_off_screen(ground_group.sprites()[0]):
            ground_group.remove(ground_group.sprites()[0])
            ground_group.add(Ground(GROUND_W - 20))

        if is_off_screen(pipe_group.sprites()[0]):
            pipe_group.remove(pipe_group.sprites()[0])
            pipe_group.remove(pipe_group.sprites()[0])
            pipes = get_random_pipes(SCREEN_W * 2)
            pipe_group.add(pipes[0])
            pipe_group.add(pipes[1])

        bird_group.update()
        ground_group.update()
        pipe_group.update()

        # ── Score: đếm khi chim qua ống ─────────────────────
        for pipe in pipe_group.sprites():
            if not pipe.scored and pipe.rect.right < bird.rect.left:
                pipe.scored = True
                score += 1                     # mỗi cặp ống tính 1 lần

        # ── Draw ─────────────────────────────────────────────
        bird_group.draw(screen)
        pipe_group.draw(screen)
        ground_group.draw(screen)
        draw_score(screen, score // 2, digits)   # //2 vì có top+bottom pipe

        if USE_CAMERA and detector:
            draw_gesture_hud(screen, detector.current_gesture(), font_small)

        pygame.display.update()

        # ── Collision ────────────────────────────────────────
        hit_ground = pygame.sprite.groupcollide(bird_group, ground_group, False, False, pygame.sprite.collide_mask)
        hit_pipe   = pygame.sprite.groupcollide(bird_group, pipe_group,   False, False, pygame.sprite.collide_mask)

        if hit_ground or hit_pipe:
            try:
                pygame.mixer.music.load(hit_sfx)
                pygame.mixer.music.play()
            except Exception:
                pass

            # ── Game Over screen ─────────────────────────────
            screen.blit(GAMEOVER_IMG, (SCREEN_W//2 - GAMEOVER_IMG.get_width()//2, 200))
            final_score = font_big.render(f"Score: {score // 2}", True, (255, 255, 255))
            screen.blit(final_score, (SCREEN_W//2 - final_score.get_width()//2, 320))
            restart_hint = font_small.render("SPACE / nắm tay → Chơi lại", True, (220,220,220))
            screen.blit(restart_hint, (SCREEN_W//2 - restart_hint.get_width()//2, 380))
            pygame.display.update()

            time.sleep(0.5)

            # Chờ restart
            waiting = True
            while waiting:
                clock.tick(15)
                show_cam()
                for event in pygame.event.get():
                    if event.type == QUIT:
                        pygame.quit(); sys.exit()
                    if event.type == KEYDOWN and event.key in (K_SPACE, K_UP):
                        waiting = False
                if should_bump_from_camera():
                    waiting = False

            # Reset
            score = 0
            bird_group, bird, ground_group, pipe_group = reset_game()


# ─── Entry point ─────────────────────────────────────────────
if __name__ == "__main__":
    try:
        main()
    finally:
        if USE_CAMERA:
            cv2.destroyAllWindows()
        pygame.quit()