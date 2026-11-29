# AGENTS.md

## 프로젝트 개요

음악 파일을 고르면 비트를 분석해 4키 리듬 게임 화면으로 재생하는 단일 파일 데스크톱 앱입니다.

- 진입점: `main.py` (`python main.py`)
- GUI: tkinter (파일 선택 창)
- 분석: librosa + numpy (BPM/비트 추정, 멜 대역별 온셋 추출)
- 렌더링/재생: pygame (4레인 노트 낙하, 음악 재생)

```
select_file_and_start()        # tkinter 창, 파일 선택 후 root.destroy()
  └─ run_rhythm_game(path)     # pygame 초기화 → analyze → 게임 루프
       └─ analyze_audio_to_lanes(path, num_lanes=4)
```

## 실행 환경

- Python 3.12 기준, 가상환경/의존성 선언 파일 없음 (`requirements.txt`, `pyproject.toml` 없음)
- 외부 패키지: `numpy`, `librosa`, `pygame` / 표준 라이브러리: `tkinter`, `sys`, `os`
- 설치는 `pip install numpy librosa pygame` 수준. 새 의존성을 추가하면 이 문서에 함께 기록할 것
- pygame 창과 tkinter 창은 실제 디스플레이가 필요하므로 헤드리스 환경에서는 실행 불가

## 데이터 계약

`analyze_audio_to_lanes()`의 반환값이 두 모듈 사이의 유일한 인터페이스입니다.

```python
notes: list[dict]  # {"time": float(초), "lane": int(0~3), "hit": bool}
y, sr              # librosa가 로드한 모노 파형/샘플레이트
```

- `time`은 오디오 시작을 0으로 한 절대 시간(초)
- `lane`은 0=저음, 1=중저음, 2=중고음, 3=고음 순서이며 `LANE_COLORS`, `KEY_MAP`의 인덱스와 1:1 대응
- `hit`은 현재 채워지지 않음(항상 `False`). 판정 로직을 추가할 때 이 필드를 사용

## 수정 시 지켜야 할 것

- **레인 수 변경**: `LANES`, `KEY_MAP`, `LANE_COLORS`, `analyze_audio_to_lanes(num_lanes=...)`를 항상 함께 수정. 하나만 바꾸면 인덱스 오류 또는 색/키 매핑 불일치 발생
- **좌표계**: 화면 원점은 좌상단, 판정선은 `HIT_LINE_Y = 580`. 노트 위치는 `HIT_LINE_Y - (time_diff * NOTE_SPEED)`로 계산되므로 부호를 뒤집으면 노트가 판정선 아래에서 올라옴
- **싱크**: 노트 시간축은 `pygame.mixer.music.play()` 직후 기록한 `start_ticks` 이후의 경과 시간(`pygame.time.get_ticks()`)입니다. 믹서 버퍼 지연 때문에 오디오와 정확히 일치하지는 않으므로, 판정/싱크를 건드릴 때는 이 기준 시각을 임의로 바꾸지 말고 `clock.tick(60)` 고정 프레임을 유지할 것. 렌더링을 위해 `pygame.time.delay`/`sleep`을 넣지 말 것
- **tkinter 수명주기**: `root.destroy()` 후 pygame이 실행되고, pygame 종료 후 tkinter로 돌아오지 않음. pygame 블로킹 루프 안에서 tkinter를 다시 다루는 구조를 만들지 말 것
- **튜닝 상수**: `BEAT_WINDOW`(0.08s), 동일 레인 최소 간격(0.15s), `NOTE_SPEED`(500px/s), peak_pick의 `delta`/`wait`는 체감 난이도와 노트 밀도에 직접 영향. 값을 바꾸면 이유를 커밋 메시지나 주석으로 남길 것
- 분석 단계에서 `librosa.load()`는 모노로 리샘플링하며 첫 호출이 느림(수 초). 시작 지연을 없애려는 목적으로 분석을 게임 루프 안으로 옮기지 말 것

## 코드 스타일

- 단일 파일 구조와 3개 함수 역할 분리를 유지. 기능 추가는 새 함수로 분리하고 `main.py` 상단의 섹션 주석 구획을 따를 것
- 주석, `print` 로그, UI 문자열은 한국어. 로깅 프레임워크는 쓰지 않음
- import는 표준 라이브러리 → 서드파티 순서, 4칸 들여쓰기, `snake_case`
- 색상/크기/속도 같은 값은 함수 상단에 모아 두는 기존 방식을 따르고 매직 넘버를 인라인으로 늘리지 말 것

## 검증

자동 테스트, 린터, CI 설정이 없습니다. 변경 후 최소한 아래를 수행하세요.

```powershell
python -m py_compile main.py
```

- 분석 로직만 확인하려면 짧은 wav를 만들어 `analyze_audio_to_lanes(path)`를 직접 호출 (GUI/pygame 불필요)
- 렌더링/입력 변경은 실제 창을 띄워 확인: 음악 선택 → 노트가 판정선에 도달하는 시점 → D/F/J/K 입력 시 레인 하이라이트 → 곡 종료 시 창 닫힘
- 테스트나 린트를 새로 도입하면 이 문서의 해당 절을 갱신할 것
