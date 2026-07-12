import os
import sys
import shutil
import tempfile
import hashlib
import subprocess
import threading
import requests
from concurrent.futures import ThreadPoolExecutor

try:
    import patoolib
except ImportError:
    patoolib = None

from PyQt6.QtCore import QObject, QThread, pyqtSignal, QSize
from PyQt6.sip import isdeleted

# Apply silent run patch for patoolib on Windows
if sys.platform == "win32" and patoolib:
    original_run = patoolib.util.run

    def run_silently(*args, **kwargs):
        creationflags = subprocess.CREATE_NO_WINDOW
        if 'creationflags' not in kwargs:
            kwargs['creationflags'] = creationflags
        return original_run(*args, **kwargs)
    patoolib.util.run = run_silently


class ExtractionThread(QThread):
    finished = pyqtSignal(bool, str)

    def __init__(self, archive_path, dest_path, parent=None):
        super().__init__(parent)
        self.archive_path = archive_path
        self.dest_path = dest_path

    def run(self):
        try:
            if not patoolib:
                raise ImportError("patoolib is not installed.")
                
            if os.path.exists(self.dest_path):
                shutil.rmtree(self.dest_path)
            os.makedirs(self.dest_path, exist_ok=True)
            
            patoolib.extract_archive(self.archive_path, outdir=self.dest_path)
            
            extracted_contents = os.listdir(self.dest_path)
            if len(extracted_contents) == 1:
                sub_path = os.path.join(self.dest_path, extracted_contents[0])
                if os.path.isdir(sub_path):
                    for item in os.listdir(sub_path):
                        shutil.move(os.path.join(sub_path, item), os.path.join(self.dest_path, item))
                    os.rmdir(sub_path)
                    
            self.finished.emit(True, "")
        except Exception as e:
            self.finished.emit(False, str(e))


class DownloadThread(QThread):
    progress_updated = pyqtSignal(int)
    download_finished = pyqtSignal(bool, str)

    def __init__(self, download_url, temp_file_path=None, part_paths=None, parent=None):
        super().__init__(parent)
        self.download_url = download_url
        self.temp_file_path = temp_file_path
        self.part_paths = part_paths
        self._is_paused = False
        self._is_cancelled = False
        self.is_success = False
        self.lock = threading.Lock()
        self.last_emitted_percent = -1

    def pause(self):
        self._is_paused = True

    def cancel(self):
        self._is_cancelled = True

    def run(self):
        try:
            if not self.temp_file_path:
                with tempfile.NamedTemporaryFile(delete=False, suffix='.zip') as tmp_file:
                    self.temp_file_path = tmp_file.name
            
            headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"}
            head_response = requests.head(self.download_url, headers=headers, allow_redirects=True, timeout=15)
            
            url = head_response.url
            accept_ranges = head_response.headers.get("Accept-Ranges") == "bytes"
            content_length = head_response.headers.get("Content-Length")
            
            if accept_ranges and content_length:
                total_bytes = int(content_length)
                num_threads = 4
                part_size = total_bytes // num_threads
                ranges = []
                
                for i in range(num_threads):
                    start = i * part_size
                    end = (start + part_size - 1) if i < num_threads - 1 else total_bytes - 1
                    ranges.append((start, end))
                
                if not self.part_paths:
                    part_files = [tempfile.NamedTemporaryFile(delete=False, suffix=f'.part{i}') for i in range(num_threads)]
                    self.part_paths = [pf.name for pf in part_files]
                    for pf in part_files:
                        pf.close()
                
                downloaded_bytes = [0] * num_threads
                for i in range(num_threads):
                    if os.path.exists(self.part_paths[i]):
                        downloaded_bytes[i] = os.path.getsize(self.part_paths[i])
                
                def download_part(idx):
                    start, end = ranges[idx]
                    current_offset = downloaded_bytes[idx]
                    
                    if start + current_offset > end:
                        return
                    
                    part_headers = {
                        "User-Agent": headers["User-Agent"],
                        "Range": f"bytes={start + current_offset}-{end}"
                    }
                    mode = 'ab' if current_offset > 0 else 'wb'
                    
                    with requests.get(url, headers=part_headers, stream=True, timeout=30) as r:
                        r.raise_for_status()
                        if current_offset > 0 and r.status_code != 206:
                            current_offset = 0
                            mode = 'wb'
                        with open(self.part_paths[idx], mode) as f:
                            for chunk in r.iter_content(chunk_size=16384):
                                if self._is_paused or self._is_cancelled:
                                    break
                                if chunk:
                                    f.write(chunk)
                                    downloaded_bytes[idx] += len(chunk)
                                    total_downloaded = sum(downloaded_bytes)
                                    percent = int((total_downloaded / total_bytes) * 100)
                                    with self.lock:
                                        if percent > self.last_emitted_percent:
                                            self.last_emitted_percent = percent
                                            self.progress_updated.emit(percent)
                
                with ThreadPoolExecutor(max_workers=num_threads) as executor:
                    list(executor.map(download_part, range(num_threads)))
                
                if self._is_paused or self._is_cancelled:
                    if self._is_cancelled:
                        for path in self.part_paths:
                            try: os.remove(path)
                            except Exception: pass
                        try: os.remove(self.temp_file_path)
                        except Exception: pass
                        self.temp_file_path = None
                        self.part_paths = None
                    self.is_success = False
                else:
                    with open(self.temp_file_path, 'wb') as outfile:
                        for path in self.part_paths:
                            with open(path, 'rb') as infile:
                                shutil.copyfileobj(infile, outfile)
                            try:
                                os.remove(path)
                            except Exception:
                                pass
                    self.is_success = True
            else:
                current_offset = 0
                if os.path.exists(self.temp_file_path):
                    current_offset = os.path.getsize(self.temp_file_path)
                
                req_headers = dict(headers)
                if current_offset > 0:
                    req_headers["Range"] = f"bytes={current_offset}-"
                
                response = requests.get(url, headers=req_headers, stream=True, timeout=30)
                response.raise_for_status()
                
                if current_offset > 0 and response.status_code != 206:
                    current_offset = 0
                
                total_bytes = int(response.headers.get("Content-Length", 0)) + current_offset
                mode = 'ab' if current_offset > 0 else 'wb'
                total_downloaded = current_offset
                with open(self.temp_file_path, mode) as f:
                    for chunk in response.iter_content(chunk_size=65536):
                        if self._is_paused or self._is_cancelled:
                            break
                        if chunk:
                            f.write(chunk)
                            total_downloaded += len(chunk)
                            if total_bytes > 0:
                                percent = int((total_downloaded / total_bytes) * 100)
                                with self.lock:
                                    if percent > self.last_emitted_percent:
                                        self.last_emitted_percent = percent
                                        self.progress_updated.emit(percent)
                
                if self._is_paused or self._is_cancelled:
                    if self._is_cancelled:
                        try: os.remove(self.temp_file_path)
                        except Exception: pass
                        self.temp_file_path = None
                    self.is_success = False
                else:
                    self.is_success = True

        except Exception as e:
            print(f"Download thread error: {e}")
            if self.temp_file_path and os.path.exists(self.temp_file_path):
                try:
                    os.remove(self.temp_file_path)
                except Exception:
                    pass
                self.temp_file_path = None
            self.is_success = False
        
        self.download_finished.emit(self.is_success, self.temp_file_path or "")


class DownloadJob:
    def __init__(self, mod_id, name, download_url, profile_name, mod_data, file_data, is_upgrade=False):
        self.mod_id = mod_id
        self.name = name
        self.download_url = download_url
        self.profile_name = profile_name
        self.mod_data = mod_data
        self.file_data = file_data
        self.is_upgrade = is_upgrade
        
        self.status = "Queued" # Queued, Downloading, Paused, Merging, Completed, Failed
        self.percent = 0
        self.thread = None
        self.temp_file_path = None
        self.part_paths = None
        self._is_paused = False


class DownloadQueueManager(QObject):
    job_state_changed = pyqtSignal(str, str, int) # mod_id, status, percent
    queue_reordered = pyqtSignal()

    def __init__(self, manager):
        super().__init__(manager)
        self.manager = manager
        self.queue = [] # List of DownloadJob
        self.panel = None # To be initialized in ModManager

    def _get_active_panel(self):
        if self.panel:
            try:
                if not isdeleted(self.panel):
                    return self.panel
            except RuntimeError:
                pass
        return None

    def add_job(self, download_url, name, profile_name, mod_data, file_data, is_upgrade=False) -> str:
        for job in self.queue:
            if job.download_url == download_url:
                return job.mod_id
        
        import hashlib
        mod_id = hashlib.md5(download_url.encode('utf-8')).hexdigest()
        
        job = DownloadJob(mod_id, name, download_url, profile_name, mod_data, file_data, is_upgrade)
        self.queue.append(job)
        
        panel = self._get_active_panel()
        if panel:
            panel.add_job_ui(mod_id, name)
            
        self.job_state_changed.emit(mod_id, "Queued", 0)
        self.process_queue()
        return mod_id

    def process_queue(self):
        active_count = sum(1 for j in self.queue if j.status == "Downloading")
        if active_count >= 2:
            return
            
        for job in self.queue:
            if job.status == "Queued":
                self.start_job(job)
                active_count += 1
                if active_count >= 2:
                    break

    def start_job(self, job):
        job.status = "Downloading"
        self.job_state_changed.emit(job.mod_id, "Downloading", job.percent)
        panel = self._get_active_panel()
        if panel:
            panel.update_job_status(job.mod_id, "Downloading")
            
        thread = DownloadThread(job.download_url, job.temp_file_path, job.part_paths, self)
        job.thread = thread
        
        thread.progress_updated.connect(lambda p: self.on_job_progress(job.mod_id, p))
        thread.download_finished.connect(lambda s, path: self.on_job_finished(job.mod_id, s, path))
        
        thread.start()

    def on_job_progress(self, mod_id, percent):
        for job in self.queue:
            if job.mod_id == mod_id:
                job.percent = percent
                self.job_state_changed.emit(mod_id, "Downloading", percent)
                panel = self._get_active_panel()
                if panel:
                    panel.update_job_progress(mod_id, percent)
                break

    def on_job_finished(self, mod_id, success, temp_file_path):
        job_to_remove = None
        for job in self.queue:
            if job.mod_id == mod_id:
                job.temp_file_path = temp_file_path
                if job.thread:
                    job.part_paths = job.thread.part_paths
                    job.thread = None
                
                if success:
                    job.status = "Completed"
                    self.job_state_changed.emit(mod_id, "Completed", 100)
                    panel = self._get_active_panel()
                    if panel:
                        panel.update_job_status(mod_id, "Completed")
                    
                    self.install_finished_job(job)
                    job_to_remove = job
                else:
                    if job._is_paused:
                        job.status = "Paused"
                        self.job_state_changed.emit(mod_id, "Paused", job.percent)
                        panel = self._get_active_panel()
                        if panel:
                            panel.update_job_status(mod_id, "Paused")
                    else:
                        job.status = "Failed"
                        self.job_state_changed.emit(mod_id, "Failed", 0)
                        panel = self._get_active_panel()
                        if panel:
                            panel.update_job_status(mod_id, "Failed")
                        self.manager.show_message(
                            self.manager.translator.translate("title_download_error"),
                            self.manager.translator.translate("msg_download_failed", e="Download failed or was interrupted."),
                            "critical"
                        )
                        job_to_remove = job
                break
                
        if job_to_remove:
            self.queue.remove(job_to_remove)
            panel = self._get_active_panel()
            if panel:
                panel.remove_job_ui(mod_id)
                
        self.process_queue()

    def install_finished_job(self, job):
        try:
            self.manager.complete_background_job(job)
        except Exception as e:
            print(f"Error background installing job {job.name}: {e}")
            self.manager.show_message(
                self.manager.translator.translate("title_error"),
                f"Failed to extract and install {job.name}: {e}",
                "critical"
            )
        finally:
            if job.temp_file_path and os.path.exists(job.temp_file_path):
                try: os.remove(job.temp_file_path)
                except Exception: pass

    def pause_job(self, mod_id):
        for job in self.queue:
            if job.mod_id == mod_id:
                if job.status == "Downloading" and job.thread:
                    job._is_paused = True
                    job.thread.pause()
                break

    def resume_job(self, mod_id):
        for job in self.queue:
            if job.mod_id == mod_id:
                if job.status == "Paused" or job.status == "Queued":
                    job.status = "Queued"
                    job._is_paused = False
                    self.job_state_changed.emit(mod_id, "Queued", job.percent)
                    panel = self._get_active_panel()
                    if panel:
                        panel.update_job_status(mod_id, "Queued")
                break
        self.process_queue()

    def cancel_job(self, mod_id):
        job_to_remove = None
        for job in self.queue:
            if job.mod_id == mod_id:
                if job.status == "Downloading" and job.thread:
                    job.thread.cancel()
                job_to_remove = job
                break
        if job_to_remove:
            self.queue.remove(job_to_remove)
            panel = self._get_active_panel()
            if panel:
                panel.remove_job_ui(mod_id)
        self.job_state_changed.emit(mod_id, "Cancelled", 0)
        self.process_queue()

    def reorder_queue(self, new_order_ids):
        active_jobs = [j for j in self.queue if j.status == "Downloading"]
        inactive_jobs = [j for j in self.queue if j.status != "Downloading"]
        
        id_to_job = {j.mod_id: j for j in inactive_jobs}
        sorted_inactive = []
        for mid in new_order_ids:
            if mid in id_to_job:
                sorted_inactive.append(id_to_job[mid])
                
        for j in inactive_jobs:
            if j not in sorted_inactive:
                sorted_inactive.append(j)
                
        self.queue = active_jobs + sorted_inactive
        self.process_queue()
