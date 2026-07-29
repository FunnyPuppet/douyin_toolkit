import os
import subprocess
import tempfile
import time
import threading

from PyQt5.QtCore import QThread, pyqtSignal

FFMPEG_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "ffmpeg", "ffmpeg.exe")


def _get_ffmpeg() -> str:
    if os.path.exists(FFMPEG_PATH):
        return FFMPEG_PATH
    return "ffmpeg"


def _remux_to_mp4(input_path: str) -> str:
    if not os.path.exists(input_path):
        return input_path
    base, _ = os.path.splitext(input_path)
    output_path = base + ".mp4"
    try:
        proc = subprocess.run(
            [_get_ffmpeg(), "-y", "-i", input_path, "-c", "copy",
             "-movflags", "+faststart", output_path],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
            timeout=300,
        )
        if proc.returncode == 0 and os.path.exists(output_path):
            os.remove(input_path)
            return output_path
    except Exception:
        pass
    return input_path


class RecordingThread(QThread):
    recording_started = pyqtSignal(int)
    recording_finished = pyqtSignal(int, str)
    recording_error = pyqtSignal(int, str)
    log_signal = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tasks: dict[int, dict] = {}
        self._lock = threading.Lock()
        self._running = False

    def stop(self):
        self._running = False
        tasks_to_stop = []
        with self._lock:
            for task_id in list(self._tasks.keys()):
                info = self._tasks.pop(task_id, None)
                if info:
                    tasks_to_stop.append((task_id, info))
        for task_id, info in tasks_to_stop:
            self._stop_and_remux(task_id, info)

    def _stop_and_remux(self, task_id: int, info: dict):
        self._stop_task(task_id, info)
        filepath = info["file_path"]

        stderr_log = info.get("stderr_log", "")
        if stderr_log and os.path.exists(stderr_log):
            try:
                os.remove(stderr_log)
            except Exception:
                pass

        if os.path.exists(filepath) and os.path.getsize(filepath) > 0:
            self.log_signal.emit(f"[录制] 任务 #{task_id} 正在转封装为 MP4...")
            final_path = _remux_to_mp4(filepath)
            size = os.path.getsize(final_path) if os.path.exists(final_path) else 0
            self.log_signal.emit(f"[录制] 任务 #{task_id} 录制完成: {os.path.basename(final_path)} ({size / 1024 / 1024:.1f} MB)")
            self.recording_finished.emit(task_id, final_path)
        else:
            self.log_signal.emit(f"[录制] 任务 #{task_id} 录制文件为空，跳过")
            self.recording_error.emit(task_id, "录制文件为空")

    def run(self):
        self._running = True

    def _stop_task(self, task_id: int, info: dict):
        proc = info.get("process")
        stderr_file = info.get("stderr_file")
        if proc and proc.poll() is None:
            self.log_signal.emit(f"[录制] 任务 #{task_id} 正在停止 ffmpeg 进程...")
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.log_signal.emit(f"[录制] 任务 #{task_id} 强制终止 ffmpeg 进程")
                proc.kill()
                proc.wait()
        if stderr_file:
            try:
                stderr_file.close()
            except Exception:
                pass

    def start_recording(self, task_id: int, stream_url: str, output_dir: str, headers: dict = None):
        with self._lock:
            if task_id in self._tasks:
                self.log_signal.emit(f"[录制] 任务 #{task_id} 已在录制中")
                return

            os.makedirs(output_dir, exist_ok=True)
            ts = time.strftime("%Y%m%d_%H%M%S")
            filename = f"{task_id}_{ts}.flv"
            filepath = os.path.join(output_dir, filename)

            cmd = [_get_ffmpeg(), "-y"]
            if headers:
                if "Cookie" in headers:
                    cmd.extend(["-cookies", headers["Cookie"]])
                if "Referer" in headers:
                    cmd.extend(["-referer", headers["Referer"]])
                if "User-Agent" in headers:
                    cmd.extend(["-user_agent", headers["User-Agent"]])
            cmd.extend(["-i", stream_url, "-c", "copy", "-f", "flv", filepath])

            self.log_signal.emit(f"[录制] 任务 #{task_id} 执行命令: ffmpeg ... -f flv {filename}")

            stderr_log = os.path.join(output_dir, f"{task_id}_{ts}_ffmpeg.log")
            stderr_fh = None
            try:
                stderr_fh = open(stderr_log, "w", encoding="utf-8")
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=stderr_fh,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
            except Exception as e:
                if stderr_fh:
                    stderr_fh.close()
                self.log_signal.emit(f"[录制] 任务 #{task_id} 启动失败: {e}")
                self.recording_error.emit(task_id, str(e))
                return

            self._tasks[task_id] = {
                "process": proc,
                "file_path": filepath,
                "started_at": ts,
                "stderr_file": stderr_fh,
                "stderr_log": stderr_log,
            }

            self.recording_started.emit(task_id)

    def stop_recording(self, task_id: int):
        with self._lock:
            info = self._tasks.pop(task_id, None)
            if not info:
                return
            self._stop_task(task_id, info)
            filepath = info["file_path"]

            stderr_log = info.get("stderr_log", "")
            if stderr_log and os.path.exists(stderr_log):
                try:
                    with open(stderr_log, "r", encoding="utf-8", errors="ignore") as f:
                        log_content = f.read()
                    for line in log_content.split("\n"):
                        line = line.strip()
                        if line and ("error" in line.lower() or "fail" in line.lower()):
                            self.log_signal.emit(f"[录制] 任务 #{task_id} ffmpeg: {line}")
                    os.remove(stderr_log)
                except Exception:
                    pass

            if os.path.exists(filepath) and os.path.getsize(filepath) > 0:
                self.log_signal.emit(f"[录制] 任务 #{task_id} 正在转封装为 MP4...")
                final_path = _remux_to_mp4(filepath)
                size = os.path.getsize(final_path) if os.path.exists(final_path) else 0
                self.log_signal.emit(f"[录制] 任务 #{task_id} 录制完成: {os.path.basename(final_path)} ({size / 1024 / 1024:.1f} MB)")
                self.recording_finished.emit(task_id, final_path)
            else:
                self.log_signal.emit(f"[录制] 任务 #{task_id} 录制文件为空或不存在")
                self.recording_error.emit(task_id, "录制文件为空")

    def is_recording(self, task_id: int) -> bool:
        with self._lock:
            return task_id in self._tasks

    def is_recording_any(self) -> bool:
        with self._lock:
            return len(self._tasks) > 0

    def get_recording_info(self, task_id: int) -> dict | None:
        with self._lock:
            info = self._tasks.get(task_id)
            if not info:
                return None
            filepath = info["file_path"]
            size = os.path.getsize(filepath) if os.path.exists(filepath) else 0
            return {
                "file_path": filepath,
                "file_size": size,
                "started_at": info["started_at"],
            }