import cv2
import pygame
import sys
import time
import random
import numpy as np
import pyaudio

# --- 1. CORE SETUP ---
try:
    import mediapipe.python.solutions.hands as mp_hands
    import mediapipe.python.solutions.drawing_utils as mp_draw
except ImportError:
    from mediapipe.solutions import hands as mp_hands
    from mediapipe.solutions import drawing_utils as mp_draw

hands = mp_hands.Hands(max_num_hands=2, min_detection_confidence=0.7, min_tracking_confidence=0.5)
pygame.mixer.init()

# --- AUDIO SETUP ---
CHUNK = 1024
p = pyaudio.PyAudio()
try:
    stream = p.open(format=pyaudio.paInt16, channels=1, rate=44100, input=True, frames_per_buffer=CHUNK)
    audio_enabled = True
except:
    audio_enabled = False

# COLORS
PURPLE_NEON = (255, 0, 180)
CYAN_NEON   = (255, 255, 0)
WHITE       = (255, 255, 255)
RED         = (50, 50, 255)
GOLD        = (0, 215, 255)
GREEN_NEON  = (0, 255, 100)

# ASSETS
snare_img  = cv2.imread('Drum/snare.png')
cymbal_img = cv2.imread('Drum/cymbal.png')

try:
    kit_sounds = [
        [pygame.mixer.Sound('Drum/sound1.mp3'), pygame.mixer.Sound('Drum/sound2.mp3')],
        [pygame.mixer.Sound('Xylophone/sound3.mp3'), pygame.mixer.Sound('Xylophone/sound4.mp3')],
        [pygame.mixer.Sound(f'piano sounds/{n}.wav') for n in ["C","D","E","F","G","A","B"]],
        [pygame.mixer.Sound(f'Organ/{n}.wav') for n in ["C","D","E","F","G","A","B"]]
    ]
except:
    print("Sound Error: Check folders for wav/mp3 files.")

# --- 2. VISUAL SYSTEMS ---
particles = []

def create_particles(x, y, color):
    for _ in range(20):
        vx, vy = random.uniform(-15, 15), random.uniform(-20, 5)
        particles.append([x, y, vx, vy, 20, color, random.randint(8, 15)])

def update_particles(img):
    for pt in particles[:]:
        pt[2] *= 0.95; pt[3] += 1.2; pt[0] += pt[2]; pt[1] += pt[3]; pt[4] -= 1
        if pt[4] <= 0:
            particles.remove(pt)
        else:
            current_size = int(pt[6] * (pt[4] / 20))
            cv2.circle(img, (int(pt[0]), int(pt[1])), current_size + 2, pt[5], 1)
            cv2.circle(img, (int(pt[0]), int(pt[1])), current_size, WHITE if pt[4] > 15 else pt[5], -1)

def draw_music_note(img, x, y, color, size_scale=1):
    s = size_scale
    cv2.circle(img, (x, y), int(5*s), color, -1)
    cv2.circle(img, (x+int(15*s), y-int(5*s)), int(5*s), color, -1)
    cv2.line(img, (x+int(5*s), y), (x+int(5*s), y-int(25*s)), color, int(3*s))
    cv2.line(img, (x+int(20*s), y-int(5*s)), (x+int(20*s), y-int(30*s)), color, int(3*s))
    cv2.line(img, (x+int(5*s), y-int(25*s)), (x+int(20*s), y-int(30*s)), color, int(3*s))

def draw_disco_ball(img, w, h):
    center_x = w // 2
    cv2.line(img, (center_x, 0), (center_x, 40), (200, 200, 200), 2)
    cv2.circle(img, (center_x, 80), 40, (180, 180, 180), -1)
    for _ in range(10):
        color = random.choice(disco_colors)
        overlay = img.copy()
        cv2.line(overlay, (center_x, 80), (random.randint(0, w), random.randint(h//2, h)), color, 2)
        cv2.addWeighted(overlay, 0.3, img, 0.7, 0, img)

# ── FIX 1: Helper to draw hand landmarks + fingertip dot for ALL modes ──────
def draw_hand_visuals(img, hand_lms, w, h, color=WHITE):
    """Draw skeleton landmarks only — no fingertip dot."""
    mp_draw.draw_landmarks(img, hand_lms, mp_hands.HAND_CONNECTIONS)
    cx = int(hand_lms.landmark[8].x * w)
    cy = int(hand_lms.landmark[8].y * h)
    return cx, cy

# ── FIX 2: BPM calculation ───────────────────────────────────────────────────
def calculate_bpm(hit_times_list):
    """Return BPM from the last 8 hits within the last 5 seconds."""
    now = time.time()
    recent = [t for t in hit_times_list if now - t < 5.0]
    if len(recent) < 2:
        return 0
    intervals = [recent[i+1] - recent[i] for i in range(len(recent)-1)]
    avg_interval = sum(intervals) / len(intervals)
    return int(60.0 / avg_interval) if avg_interval > 0 else 0

# --- 3. APP STATE ---
app_state = "MENU"
instrument_mode = 0
available_instruments = ["DRUMS", "XYLO", "PIANO", "ORGAN"]
disco_mode  = False
disco_colors = [(255, 0, 255), (0, 255, 255), (255, 255, 0), (0, 255, 0)]
menu_expanded   = False
menu_hover_timer = 0
# ── FIX 3: separate loading-bar timer for the hamburger hover ────────────────
hamburger_load_timer = 0

selection_timer, selected_index = 0, -1
menu_timer, mode_timer, back_timer = 0, 0, 0
snare_active, cymbal_active = False, False
last_piano_hits = [False] * 7
hit_times, bpm = [], 0

# --- TUTORIAL SYSTEM (Twinkle Twinkle Little Star) ---
hymn_active = False
hymn_step   = 0
hymn_notes  = [0, 0, 4, 4, 5, 5, 4]   # C C G G A A G
tut_btn_timer = 0

cap = cv2.VideoCapture(0)
win_name = "Ta-Dum with Music Instruments"
cv2.namedWindow(win_name, cv2.WINDOW_NORMAL)

while cap.isOpened():
    if audio_enabled:
        try:
            data = np.frombuffer(stream.read(CHUNK, exception_on_overflow=False), dtype=np.int16)
            if np.max(np.abs(data)) > 12000:
                disco_mode = not disco_mode
                time.sleep(0.2)
        except:
            pass

    success, img = cap.read()
    if not success:
        break
    img = cv2.flip(img, 1)
    h, w, _ = img.shape
    results = hands.process(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))

    current_theme = random.choice(disco_colors) if disco_mode else (PURPLE_NEON if instrument_mode == 0 else CYAN_NEON)
    if not disco_mode and instrument_mode == 2: current_theme = (0, 255, 0)
    if not disco_mode and instrument_mode == 3: current_theme = GOLD

    # ── FIX 2: Recalculate BPM every frame, keep only last 8 hits ────────────
    hit_times = [t for t in hit_times if time.time() - t < 10.0]
    if len(hit_times) > 8:
        hit_times = hit_times[-8:]
    bpm = calculate_bpm(hit_times)

    # =========================================================================
    #  MENU STATE
    # =========================================================================
    if app_state == "MENU":
        cv2.putText(img, "Ta-Dum", (w//2-140, 80), cv2.FONT_HERSHEY_TRIPLEX, 1.8, (200, 0, 100), 8)
        cv2.putText(img, "Ta-Dum", (w//2-140, 80), cv2.FONT_HERSHEY_TRIPLEX, 1.8, PURPLE_NEON, 4)
        draw_music_note(img, w//2+150, 85, PURPLE_NEON, 1.5)

        subtitle   = "with music instruments"
        text_size  = cv2.getTextSize(subtitle, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)[0]
        cv2.putText(img, subtitle, ((w - text_size[0]) // 2, 125), cv2.FONT_HERSHEY_SIMPLEX, 0.7, CYAN_NEON, 2)

        credits_text = "Made By: Faisal and Rafay "
        c_size       = cv2.getTextSize(credits_text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)[0]
        c_start_x    = (w - (c_size[0] + 20)) // 2
        cv2.putText(img, credits_text, (c_start_x, h - 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, WHITE, 1)
        cv2.circle(img, (c_start_x + c_size[0] + 10, h - 37), 8, WHITE, 1)
        cv2.putText(img, "c", (c_start_x + c_size[0] + 6, h - 33), cv2.FONT_HERSHEY_SIMPLEX, 0.4, WHITE, 1)

        bx1, by1, bx2, by2 = w//2-200, h//2-80, w//2+200, h//2+80
        cv2.rectangle(img, (bx1, by1), (bx2, by2), PURPLE_NEON, 3)
        cv2.putText(img, "HOVER TO START", (w//2-140, h//2+15), cv2.FONT_HERSHEY_SIMPLEX, 1, PURPLE_NEON, 2)

        hand_in_box = False
        if results.multi_hand_landmarks:
            for hand_lms in results.multi_hand_landmarks:
                cx, cy = draw_hand_visuals(img, hand_lms, w, h)
                if bx1 < cx < bx2 and by1 < cy < by2:
                    hand_in_box = True

        if hand_in_box:
            if menu_timer == 0: menu_timer = time.time()
            elapsed = time.time() - menu_timer
            bar_fill = int((min(elapsed, 2.0) / 2.0) * (bx2 - bx1))
            cv2.rectangle(img, (bx1, by2+20), (bx2, by2+40), WHITE, 2)
            cv2.rectangle(img, (bx1, by2+20), (bx1 + bar_fill, by2+40), PURPLE_NEON, -1)
            pct = int((min(elapsed, 2.0) / 2.0) * 100)
            cv2.putText(img, f"{pct}%", (w//2 - 20, by2 + 37), cv2.FONT_HERSHEY_SIMPLEX, 0.5, WHITE, 1)
            if elapsed > 2:
                app_state = "PLAYING"
        else:
            menu_timer = 0

    # =========================================================================
    #  PLAYING STATE
    # =========================================================================
    elif app_state == "PLAYING":
        cv2.putText(img, "Ta-Dum", (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.5, WHITE, 1)
        draw_music_note(img, 100, 40, WHITE, size_scale=0.6)

        mode_name = available_instruments[instrument_mode]
        sw_x1, sw_y1, sw_x2, sw_y2 = w//2-90, h-70, w//2+90, h-20
        cv2.rectangle(img, (sw_x1, sw_y1), (sw_x2, sw_y2), current_theme, 2)
        text_size = cv2.getTextSize(mode_name, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)[0]
        cv2.putText(img, mode_name, (sw_x1 + (180 - text_size[0]) // 2, sw_y1+35), cv2.FONT_HERSHEY_SIMPLEX, 0.6, current_theme, 2)

        bk_x1, bk_y1, bk_x2, bk_y2 = 20, h-70, 120, h-20
        cv2.rectangle(img, (bk_x1, bk_y1), (bk_x2, bk_y2), RED, 2)
        cv2.putText(img, "BACK", (bk_x1+20, bk_y1+35), cv2.FONT_HERSHEY_SIMPLEX, 0.6, RED, 2)

        # --- TUTORIAL button (Piano / Organ only) ---
        tutorial_available = instrument_mode in [2, 3]
        if tutorial_available:
            tx1, ty1, tx2, ty2 = w-220, 10, w-80, 55
            box_width, box_height = tx2 - tx1, ty2 - ty1
            (text_w, text_h), _ = cv2.getTextSize("TUTORIAL", cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            text_x = tx1 + (box_width  - text_w) // 2
            text_y = ty1 + (box_height + text_h) // 2
            color  = GREEN_NEON if hymn_active else WHITE
            cv2.rectangle(img, (tx1, ty1), (tx2, ty2), color, 2)
            cv2.putText(img, "TUTORIAL", (text_x, text_y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

        if not menu_expanded:
            target = hymn_notes[hymn_step] if hymn_active else -1

            # ── PIANO ──────────────────────────────────────────────────────────
            if instrument_mode == 2:
                key_w = w // 7
                for i in range(7):
                    kx1, ky1, kx2, ky2 = i * key_w, h-350, (i+1)*key_w, h-150
                    is_target = (i == target)
                    hit = False
                    if results.multi_hand_landmarks:
                        for hand_lms in results.multi_hand_landmarks:
                            cx = int(hand_lms.landmark[8].x * w)
                            cy = int(hand_lms.landmark[8].y * h)
                            if kx1 < cx < kx2 and ky1 < cy < ky2:
                                hit = True
                                if not last_piano_hits[i]:
                                    kit_sounds[2][i].play()
                                    create_particles(cx, cy, current_theme)
                                    hit_times.append(time.time())   # FIX 2: track hits
                                    if is_target:
                                        hymn_step = (hymn_step + 1) % len(hymn_notes)
                    last_piano_hits[i] = hit
                    color = (GREEN_NEON if (is_target and (int(time.time()*5) % 2 == 0))
                             else (current_theme if hit else WHITE))
                    cv2.rectangle(img, (kx1, ky1), (kx2, ky2), color, -1 if hit else (4 if is_target else 2))
                    cv2.putText(img, ["C","D","E","F","G","A","B"][i],
                                (kx1+20, ky2-20), cv2.FONT_HERSHEY_SIMPLEX, 1.2,
                                (0,0,0) if hit else WHITE, 2)

                # FIX 1: Draw hand visuals on top of piano keys
                if results.multi_hand_landmarks:
                    for hand_lms in results.multi_hand_landmarks:
                        draw_hand_visuals(img, hand_lms, w, h, current_theme)

            # ── ORGAN ──────────────────────────────────────────────────────────
            elif instrument_mode == 3:
                pipe_w  = w // 10
                start_x = (w - (pipe_w * 7)) // 2
                for i in range(7):
                    px1 = start_x + (i * pipe_w)
                    py1 = 100
                    px2 = start_x + (i * pipe_w) + pipe_w - 15
                    py2 = h - 200
                    is_target = (i == target)
                    hit = False
                    if results.multi_hand_landmarks:
                        for hand_lms in results.multi_hand_landmarks:
                            cx = int(hand_lms.landmark[8].x * w)
                            cy = int(hand_lms.landmark[8].y * h)
                            if px1 < cx < px2 and py1 < cy < py2:
                                hit = True
                                if not last_piano_hits[i]:
                                    kit_sounds[3][i].play()
                                    create_particles(cx, cy, GOLD)
                                    hit_times.append(time.time())   # FIX 2: track hits
                                    if is_target:
                                        hymn_step = (hymn_step + 1) % len(hymn_notes)
                    last_piano_hits[i] = hit
                    p_color = (GREEN_NEON if (is_target and (int(time.time()*5) % 2 == 0))
                               else (GOLD if hit else (150, 150, 150)))
                    cv2.rectangle(img, (px1, py1), (px2, py2), p_color, -1 if hit else (4 if is_target else 2))
                    cv2.rectangle(img, (px1-5, py1), (px2+5, py1+15), p_color if hit or is_target else WHITE, -1)
                    cv2.putText(img, ["C","D","E","F","G","A","B"][i],
                                (px1+10, py2+40), cv2.FONT_HERSHEY_TRIPLEX, 0.8,
                                p_color if hit or is_target else WHITE, 1)

                # FIX 1: Draw hand visuals on top of organ pipes
                if results.multi_hand_landmarks:
                    for hand_lms in results.multi_hand_landmarks:
                        draw_hand_visuals(img, hand_lms, w, h, GOLD)

            # ── DRUMS / XYLO ───────────────────────────────────────────────────
            else:
                stage_w  = int(w * 0.8)
                stage_h  = int(h * 0.45)
                stage_x  = (w - stage_w) // 2
                stage_y  = int(h * 0.15)
                gap      = int(w * 0.1)
                box1 = (stage_x,                        stage_y,
                        stage_x + (stage_w // 2) - gap, stage_y + stage_h)
                box2 = (stage_x + (stage_w // 2) + gap, stage_y,
                        stage_x + stage_w,               stage_y + stage_h)

                s_hit, c_hit = False, False
                if results.multi_hand_landmarks:
                    for hand_lms in results.multi_hand_landmarks:
                        draw_hand_visuals(img, hand_lms, w, h, WHITE)   # FIX 1 (was already here via mp_draw)
                        cx = int(hand_lms.landmark[8].x * w)
                        cy = int(hand_lms.landmark[8].y * h)
                        if box1[0] < cx < box1[2] and box1[1] < cy < box1[3]: s_hit = True
                        if box2[0] < cx < box2[2] and box2[1] < cy < box2[3]: c_hit = True

                snd = kit_sounds[instrument_mode]
                if s_hit and not snare_active:
                    snd[0].play(); create_particles(box1[0]+50, box1[1]+50, current_theme)
                    hit_times.append(time.time())
                if c_hit and not cymbal_active:
                    snd[1].play(); create_particles(box2[0]+50, box2[1]+50, current_theme)
                    hit_times.append(time.time())
                snare_active, cymbal_active = s_hit, c_hit

                if instrument_mode == 0:
                    for box, asset in [(box1, snare_img), (box2, cymbal_img)]:
                        if asset is not None:
                            img[box[1]:box[3], box[0]:box[2]] = cv2.resize(asset, (box[2]-box[0], box[3]-box[1]))
                else:
                    for act, box, lbl in [(snare_active, box1, "LOW"), (cymbal_active, box2, "HIGH")]:
                        cv2.rectangle(img, (box[0], box[1]), (box[2], box[3]),
                                      WHITE if act else current_theme, -1 if act else 3)
                        cv2.putText(img, lbl, (box[0]+20, box[1]+50), 1, 1.2,
                                    (0,0,0) if act else WHITE, 2)

            # ── SHARED UI: hover logic for mode-switch, back, tutorial ─────────
            if results.multi_hand_landmarks:
                for hand_lms in results.multi_hand_landmarks:
                    cx = int(hand_lms.landmark[8].x * w)
                    cy = int(hand_lms.landmark[8].y * h)

                    # Mode switch button
                    if sw_x1 < cx < sw_x2 and sw_y1 < cy < sw_y2:
                        if mode_timer == 0: mode_timer = time.time()
                        if time.time() - mode_timer > 1.5:
                            instrument_mode = (instrument_mode + 1) % 4
                            mode_timer = time.time()
                    else:
                        mode_timer = 0

                    # Back button
                    if bk_x1 < cx < bk_x2 and bk_y1 < cy < bk_y2:
                        if back_timer == 0: back_timer = time.time()
                        if time.time() - back_timer > 1.5:
                            app_state = "MENU"; back_timer = 0
                    else:
                        back_timer = 0

                    # Tutorial button
                    if tutorial_available and tx1 < cx < tx2 and ty1 < cy < ty2:
                        if tut_btn_timer == 0: tut_btn_timer = time.time()
                        if time.time() - tut_btn_timer > 1.2:
                            hymn_active = not hymn_active
                            hymn_step   = 0
                            tut_btn_timer = time.time()
                    else:
                        tut_btn_timer = 0

        # BPM display (show dash when no hits yet)
        bpm_label = f"BPM: {bpm}" if bpm > 0 else "BPM: --"
        cv2.putText(img, bpm_label, (w-160, h-100), cv2.FONT_HERSHEY_SIMPLEX, 0.7, current_theme, 2)

    # =========================================================================
    #  HAMBURGER MENU  (drawn after state blocks so it's always on top)
    # =========================================================================
    mx, my, mw, mh = w-60, 10, 45, 45
    # cv2.rectangle(img, (mx, my), (mx+mw, my+mh), (40, 40, 40), -1)     # subtle background
    # cv2.rectangle(img, (mx, my), (mx+mw, my+mh), WHITE, 1)
    for i in range(3):
        cv2.line(img, (mx+8, my+12+(i*10)), (mx+37, my+12+(i*10)), WHITE, 2)

    # FIX 1 & FIX 3: always draw hand, always show loading bar for hamburger
    if results.multi_hand_landmarks:
        for hand_lms in results.multi_hand_landmarks:
            cx = int(hand_lms.landmark[8].x * w)
            cy = int(hand_lms.landmark[8].y * h)

            # ── Hamburger hover (NO loading bar, just toggle after hold) ─────
            if mx < cx < mx+mw and my < cy < my+mh:
                if hamburger_load_timer == 0:
                    hamburger_load_timer = time.time()
                elapsed = time.time() - hamburger_load_timer
                if elapsed > 1.2:
                    menu_expanded = not menu_expanded
                    hamburger_load_timer = time.time()
            else:
                hamburger_load_timer = 0

            # ── Menu item selection ───────────────────────────────────────────
            if menu_expanded:
                for i in range(4):
                    iy = 150 + (i * 100)
                    if w-200 < cx < w and iy-50 < cy < iy+20:
                        if selected_index != i:
                            selected_index = i
                            selection_timer = time.time()
                        if time.time() - selection_timer > 1.5:
                            instrument_mode = i
                            menu_expanded   = False
                if cx < w-220:
                    menu_expanded = False

    if menu_expanded:
        overlay = img.copy()
        cv2.rectangle(overlay, (w-200, 0), (w, h), (20, 20, 20), -1)
        cv2.addWeighted(overlay, 0.8, img, 0.2, 0, img)
        for i, inst in enumerate(available_instruments):
            iy = 150 + (i * 100)
            col = current_theme if instrument_mode == i else WHITE
            cv2.putText(img, inst, (w-180, iy), cv2.FONT_HERSHEY_SIMPLEX, 0.7, col, 2)

            # Prominent full-width loading bar (like HOVER TO START)
            if selected_index == i and menu_expanded:
                elapsed_sel = time.time() - selection_timer
                bar_w_total = 180   # matches menu panel width minus padding
                bar_fill = int((min(elapsed_sel, 1.5) / 1.5) * bar_w_total)
                bar_x1b, bar_y1b = w-195, iy + 12
                bar_x2b, bar_y2b = w-15,  iy + 32
                cv2.rectangle(img, (bar_x1b, bar_y1b), (bar_x2b, bar_y2b), WHITE, 2)
                cv2.rectangle(img, (bar_x1b, bar_y1b), (bar_x1b + bar_fill, bar_y2b), current_theme, -1)
                pct = int((min(elapsed_sel, 1.5) / 1.5) * 100)
                cv2.putText(img, f"{pct}%", (bar_x1b + bar_w_total//2 - 15, bar_y2b - 4),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.45, WHITE, 1)

    # =========================================================================
    if disco_mode: draw_disco_ball(img, w, h)
    update_particles(img)
    cv2.imshow(win_name, img)
    if cv2.waitKey(1) & 0xFF == ord('q') or cv2.getWindowProperty(win_name, cv2.WND_PROP_VISIBLE) < 1:
        break

cap.release()
cv2.destroyAllWindows()
pygame.quit()