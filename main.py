import sys
import os
import tkinter as tk
from tkinter import filedialog, messagebox
import numpy as np
import librosa
import pygame

# ==========================================
# 1. 오디오 분석 & 4채널 주요 비트 캡쳐 엔진
# ==========================================


def analyze_audio_to_lanes(audio_path, num_lanes=4):
    print("음악 주요 비트 분석 중... (시간이 잠시 소요될 수 있습니다)")
    y, sr = librosa.load(audio_path)

    # 1. 박자(BPM & 비트 타임) 추정 - 사람이 느끼는 기본 템포 기준
    tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
    beat_times = librosa.frames_to_time(beat_frames, sr=sr)

    # 2. 멜-스펙트로그램으로 주파수 대역 분할 (4채널 추천: 저음/중저음/중고음/고음)
    S = librosa.feature.melspectrogram(y=y, sr=sr, n_mels=num_lanes, fmax=8000)
    log_S = librosa.power_to_db(S, ref=np.max)

    raw_notes = []
    hop_length = 512
    frames = log_S.shape[1]
    times = librosa.frames_to_time(
        np.arange(frames), sr=sr, hop_length=hop_length)

    # 3. 강한 피크만 추출 (delta를 높여 자잘한 주파수 잡음 제거)
    for lane in range(num_lanes):
        onset_env = librosa.onset.onset_strength(
            S=log_S[lane:lane+1, :], sr=sr)
        # delta=1.5, wait=12로 설정하여 너무 촘촘하게 노드가 생성되는 것을 방지
        peaks = librosa.util.peak_pick(
            onset_env, pre_max=4, post_max=4, pre_avg=4, post_avg=6, delta=1.5, wait=12
        )
        for p in peaks:
            raw_notes.append((times[p], lane))

    # 4. 필터링: 메인 비트 시점 근처에 존재하는 온셋 위주로 스냅/정제
    final_notes = []
    BEAT_WINDOW = 0.08  # 비트 지점 전후 80ms 이내의 강한 타격만 동기화

    for t, lane in raw_notes:
        # 가장 가까운 메인 비트와의 시간 차이 계산
        if len(beat_times) > 0:
            min_diff = np.min(np.abs(beat_times - t))
            # 메인 비트 근처이거나 정말 강한 온셋일 때만 노트로 채택
            if min_diff < BEAT_WINDOW:
                final_notes.append({"time": t, "lane": lane, "hit": False})

    # 중복 시간(너무 짧은 간격) 노트 정리 (최소 노트 간격 0.12초 보장)
    final_notes.sort(key=lambda x: x["time"])
    filtered_notes = []
    last_time_per_lane = [-1.0] * num_lanes

    for note in final_notes:
        lane = note["lane"]
        if note["time"] - last_time_per_lane[lane] >= 0.15:  # 동일 라인 최소 0.15초 간격
            filtered_notes.append(note)
            last_time_per_lane[lane] = note["time"]

    print(
        f"분석 완료: 총 {len(filtered_notes)}개 핵심 노트 생성됨. (BPM: {int(np.round(np.atleast_1d(tempo)[0]))})")
    return filtered_notes, y, sr

# ==========================================
# 2. Pygame 실시간 노트 그래픽 엔진 (4Key)
# ==========================================


def run_rhythm_game(audio_path):
    LANES = 4
    notes, y, sr = analyze_audio_to_lanes(audio_path, num_lanes=LANES)

    pygame.init()
    pygame.mixer.init()

    SCREEN_WIDTH = 600
    SCREEN_HEIGHT = 700
    screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    pygame.display.set_caption("Realtime Rhythm Visualizer (4-Key)")
    clock = pygame.time.Clock()

    # 4키 매핑 (D, F, J, K)
    KEY_MAP = [pygame.K_d, pygame.K_f, pygame.K_j, pygame.K_k]
    LANE_WIDTH = 100
    BOARD_LEFT = (SCREEN_WIDTH - (LANES * LANE_WIDTH)) // 2
    HIT_LINE_Y = 580
    NOTE_SPEED = 500  # 픽셀/초

    BLACK = (15, 15, 20)
    WHITE = (255, 255, 255)
    GRAY = (60, 60, 70)
    LANE_COLORS = [
        (239, 83, 80), (92, 107, 192), (38, 166, 154), (255, 202, 40)
    ]

    pygame.mixer.music.load(audio_path)
    pygame.mixer.music.play()
    start_ticks = pygame.time.get_ticks()

    running = True
    key_pressed = [False] * LANES

    while running:
        dt = clock.tick(60) / 1000.0
        current_time = (pygame.time.get_ticks() - start_ticks) / 1000.0

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key in KEY_MAP:
                    idx = KEY_MAP.index(event.key)
                    key_pressed[idx] = True
            elif event.type == pygame.KEYUP:
                if event.key in KEY_MAP:
                    idx = KEY_MAP.index(event.key)
                    key_pressed[idx] = False

        screen.fill(BLACK)

        # 레인 및 판정선
        for i in range(LANES):
            x = BOARD_LEFT + (i * LANE_WIDTH)
            bg_color = (45, 45, 60) if key_pressed[i] else (25, 25, 30)
            pygame.draw.rect(screen, bg_color,
                             (x, 0, LANE_WIDTH, SCREEN_HEIGHT))
            pygame.draw.line(screen, GRAY, (x, 0), (x, SCREEN_HEIGHT), 1)

        pygame.draw.line(screen, GRAY, (BOARD_LEFT + LANES * LANE_WIDTH, 0),
                         (BOARD_LEFT + LANES * LANE_WIDTH, SCREEN_HEIGHT), 1)
        pygame.draw.line(screen, WHITE, (BOARD_LEFT, HIT_LINE_Y),
                         (BOARD_LEFT + LANES * LANE_WIDTH, HIT_LINE_Y), 4)

        # 노트 렌더링
        for note in notes:
            time_diff = note["time"] - current_time
            note_y = HIT_LINE_Y - (time_diff * NOTE_SPEED)

            if -50 <= note_y <= SCREEN_HEIGHT + 20:
                lane = note["lane"]
                note_x = BOARD_LEFT + (lane * LANE_WIDTH) + 6
                pygame.draw.rect(
                    screen,
                    LANE_COLORS[lane],
                    (note_x, note_y - 12, LANE_WIDTH - 12, 24),
                    border_radius=5
                )

        pygame.display.flip()

        if not pygame.mixer.music.get_busy() and current_time > 3.0:
            running = False

    pygame.quit()

# ==========================================
# 3. GUI 파일 선택 창
# ==========================================


def select_file_and_start():
    root = tk.Tk()
    root.title("리듬 게임 음악 선택")
    root.geometry("450x180")
    root.resizable(False, False)

    selected_file = {"path": None}

    def browse_file():
        file_path = filedialog.askopenfilename(
            title="음악 파일 선택",
            filetypes=[("Audio Files", "*.mp3 *.wav *.ogg"),
                       ("All Files", "*.*")]
        )
        if file_path:
            selected_file["path"] = file_path
            lbl_path.config(text=os.path.basename(file_path))

    def start_game():
        if not selected_file["path"]:
            messagebox.showwarning("경고", "음악 파일을 선택해주세요.")
            return
        root.destroy()
        run_rhythm_game(selected_file["path"])

    frame = tk.Frame(root, padx=20, pady=20)
    frame.pack(expand=True, fill="both")

    lbl_title = tk.Label(
        frame, text="플레이할 오디오 파일을 선택하세요 (4-Key)", font=("Arial", 11, "bold"))
    lbl_title.pack(pady=5)

    lbl_path = tk.Label(frame, text="선택된 파일 없음", fg="gray", font=("Arial", 9))
    lbl_path.pack(pady=5)

    btn_frame = tk.Frame(frame)
    btn_frame.pack(pady=10)

    btn_browse = tk.Button(btn_frame, text="파일 탐색",
                           width=12, command=browse_file)
    btn_browse.pack(side="left", padx=5)

    btn_start = tk.Button(btn_frame, text="게임 시작", width=12,
                          bg="#4CAF50", fg="white", command=start_game)
    btn_start.pack(side="left", padx=5)

    root.mainloop()


if __name__ == "__main__":
    select_file_and_start()
