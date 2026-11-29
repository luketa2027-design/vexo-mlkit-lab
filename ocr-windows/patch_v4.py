"""Apply narrowly scoped responsiveness fixes to the known V3 source."""
from pathlib import Path
import sys
p = Path(sys.argv[1])
s = p.read_text(encoding="utf-8-sig")
def rep(old, new):
    global s
    if old not in s:
        raise RuntimeError("V3 source differs: " + old[:100])
    s = s.replace(old, new, 1)
rep("import threading", "import threading\nfrom concurrent.futures import ThreadPoolExecutor")
rep("optuna.logging.set_verbosity(optuna.logging.WARNING)", "optuna.logging.set_verbosity(optuna.logging.WARNING)\ncv2.setNumThreads(1)\nos.environ.setdefault('OMP_THREAD_LIMIT', '1')")
rep('self.title("Laboratório OCR Offline 64-bit', 'self.title("Laboratório OCR V4 Leve 64-bit')
rep("self.engine_manager = OCREngineManager()", """self.engine_manager = OCREngineManager()
        self.manual_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="ocr")
        self.manual_future = None
        self.manual_pending = False
        self.last_completed_frame = None
        self.last_completed_params = None
        self.live_job = None
        self._preview_job = None""")
rep("self.var_scale = tk.DoubleVar(value=1.5)", "self.var_scale = tk.DoubleVar(value=1.0)")
rep('self.var_interp = tk.StringVar(value="CUBIC")','self.var_interp = tk.StringVar(value="LINEAR")')
rep("self.var_contrast = tk.DoubleVar(value=1.15)", "self.var_contrast = tk.DoubleVar(value=1.0)")
rep("self.var_clahe = tk.DoubleVar(value=1.5)", "self.var_clahe = tk.DoubleVar(value=0.0)")
rep("self.var_sharp = tk.DoubleVar(value=0.3)", "self.var_sharp = tk.DoubleVar(value=0.0)")
rep("self.var_interval_ms = tk.IntVar(value=400)", "self.var_interval_ms = tk.IntVar(value=1500)")
rep("self.var_n_trials = tk.IntVar(value=100)", "self.var_n_trials = tk.IntVar(value=20)")
rep("for val in (100, 500, 1000):", "for val in (20, 100, 500, 1000):")
rep("self.var_interval_ms, 150, 2000, 50", "self.var_interval_ms, 150, 5000, 50")
rep("self._preview_job = self.after(120, self.run_manual_once)", "self._preview_job = self.after(350, self.run_manual_once)")
rep("    def _grab_screen_once(self):", """    def _stop_live(self):
        self.live_screen_active = False
        if self.live_job is not None:
            self.after_cancel(self.live_job)
            self.live_job = None
        self.btn_live_toggle.config(text="Captura Contínua: OFF", bg=BG_INPUT)

    def _grab_screen_once(self):""")
start = s.index("    def toggle_live_screen(self):")
end = s.index("    def _render_to_label(", start)
s = s[:start] + '''    def toggle_live_screen(self):
        if self.optuna_running:
            return
        if not self.screen_roi:
            self.select_screen_roi()
            return
        if self.live_screen_active:
            self._stop_live()
        else:
            self.source_mode.set("SCREEN")
            self.live_screen_active = True
            self.btn_live_toggle.config(text="Captura Contínua: ON", bg=ACCENT_GREEN)
            self._live_loop()

    def _live_loop(self):
        self.live_job = None
        if not self.live_screen_active or self.optuna_running:
            return
        if self.manual_future is None:
            self._grab_screen_once()
            self.run_manual_once(skip_unchanged=True)
        if self.live_screen_active:
            self.live_job = self.after(max(150, int(self.var_interval_ms.get())), self._live_loop)

    def _compute_manual(self, frame, params):
        t0 = time.perf_counter()
        proc = apply_opencv_pipeline(frame, params)
        text, conf, _, boxes = self.engine_manager.run_ocr(
            proc, engine_name=params["engine"], psm=params["psm"], min_conf=params["min_conf"])
        vis = proc.copy()
        for box, _, _ in boxes:
            pts = np.array(box, dtype=np.int32).reshape((-1, 1, 2))
            cv2.polylines(vis, [pts], isClosed=True, color=(16,185,129), thickness=2)
        return text, conf, (time.perf_counter()-t0)*1000.0, vis

    def run_manual_once(self, skip_unchanged=False):
        if self.current_frame_bgr is None or self.optuna_running:
            return
        if self.manual_future is not None:
            self.manual_pending = True
            return
        params = self._get_current_params()
        if (skip_unchanged and params == self.last_completed_params
                and self.last_completed_frame is not None
                and np.array_equal(self.current_frame_bgr, self.last_completed_frame)):
            return
        source = self.current_frame_bgr
        frame = source.copy()
        self.lbl_latency.config(text="OCR processando...")
        self.manual_future = self.manual_pool.submit(self._compute_manual, frame, params)
        self.after(50, self._poll_manual, source, frame, params)

    def _poll_manual(self, source, frame, params):
        future = self.manual_future
        if future is None:
            return
        if not future.done():
            self.after(50, self._poll_manual, source, frame, params)
            return
        self.manual_future = None
        try:
            text, conf, latency_ms, vis = future.result()
            if source is self.current_frame_bgr:
                self.last_completed_frame = frame
                self.last_completed_params = params
                self._render_to_label(frame, self.canvas_orig)
                self._render_to_label(vis, self.canvas_proc)
                self.txt_output.delete("1.0", tk.END)
                self.txt_output.insert("1.0", text if text else "[Nenhum texto detectado]")
                ref = self.txt_reference.get("1.0", tk.END).strip()
                acc = calculate_accuracy(text, ref) if not self.live_screen_active else None
                self.lbl_latency.config(text=f"Latência total: {latency_ms:.1f} ms")
                self.lbl_accuracy.config(text=f"Similaridade: {acc:.1f}% (Conf: {conf:.0f}%)"
                    if acc is not None else f"Confiança: {conf:.1f}%")
        except Exception as e:
            self.lbl_latency.config(text="Erro OCR")
            log_crash_safe("Execução Manual OCR", e)
        if self.manual_pending:
            self.manual_pending = False
            self.run_manual_once()

''' + s[end:]
rep("        n_trials = int(self.var_n_trials.get())", """        self._stop_live()
        if self.manual_future is not None:
            self.lbl_optuna_status.config(text="Aguarde o quadro atual e clique Iniciar novamente.", fg=ACCENT_AMBER)
            return
        if self._preview_job is not None:
            self.after_cancel(self._preview_job)
            self._preview_job = None
        self.manual_pending = False
        n_trials = int(self.var_n_trials.get())""")
rep("""        if self.source_mode.get() == "VIDEO" and len(self.video_sample_frames) > 0:
            eval_frames = self.video_sample_frames[:5]
        else:
            eval_frames = [self.current_frame_bgr.copy()]""", """        # One reference string corresponds to exactly one frozen frame.
        eval_frames = [self.current_frame_bgr.copy()]
        self._render_to_label(eval_frames[0], self.canvas_orig)""")
rep('            for fr in eval_frames:\n                proc = apply_opencv_pipeline(fr, params)','            for fr in eval_frames:\n                start_total = time.perf_counter()\n                proc = apply_opencv_pipeline(fr, params)')
rep("                lats.append(lat_ms)", "                lats.append((time.perf_counter()-start_total)*1000.0)")
rep("latency_penalty = min(15.0, mean_lat / 40.0)", "latency_penalty = 10.0 * np.log1p(mean_lat / 1000.0)")
rep("study.optimize(objective, n_trials=n_trials, gc_after_trial=True)", "study.optimize(objective, n_trials=n_trials, gc_after_trial=False, n_jobs=1)")
# Do not reopen or move the source during optimization; reference stays frozen.
for name in ("load_image_file", "load_video_file", "select_screen_roi"):
    rep(f"    def {name}(self):\n", f"    def {name}(self):\n        if self.optuna_running:\n            return\n        self._stop_live()\n")
rep("    def on_video_seek(self, val):\n", "    def on_video_seek(self, val):\n        if self.optuna_running:\n            return\n")
# Video no longer allocates 12 full-resolution frames just to optimize one string.
a = s.index("            self.video_sample_frames = []", s.index("    def load_video_file"))
b = s.index("            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)", a)
s = s[:a] + "            self.video_sample_frames = []\n\n" + s[b:]
# Limit Tesseract hung subprocesses.
rep("img_bgr, config=config, output_type=pytesseract.Output.DICT","img_bgr, config=config, output_type=pytesseract.Output.DICT, timeout=12")
# Avoid stale callbacks caused by multiple live loops and slider-triggered OCR.
compile(s, str(p), "exec")
p.write_text(s, encoding="utf-8")
print("V4 responsiveness patch applied; Python syntax verified.")
