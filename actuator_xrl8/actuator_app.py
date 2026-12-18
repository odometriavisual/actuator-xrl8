from datetime import datetime
from pathlib import Path
from queue import Queue
from threading import Event, Lock, Thread
from time import time_ns

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
from flask import Flask

try:
    from actuator_xrl8.motor import MotorGcodeMachine as GcodeMachine
except RuntimeError:
    from actuator_xrl8.gcode_machine import NullGcodeMachine as GcodeMachine

from actuator_xrl8.gcode_interpreter import GcodeInterpreter

matplotlib.use("svg")


class ActuatorApp(Flask):
    def __init__(self, dl_dir, recorded_trajectory_sample_interval=1/100):
        Flask.__init__(
            self,
            __name__,
            static_url_path="/assets",
            static_folder="../frontend/dist/assets",
        )

        self.recorded_trajectory_sample_interval = recorded_trajectory_sample_interval

        self.dl_dir = Path(dl_dir)
        if not self.dl_dir.is_dir():
            self.dl_dir.mkdir()

        self.ws = None
        self.last_trajectory_ts = None

        self.machine = GcodeMachine()
        self.interpreter = None
        self.running = False
        self.recording = False
        self.last_gcode = None
        self.pause_request = False

        self.recorded_trajectory_lock = Lock()
        self.recorded_trajectory_timestamps = []
        self.recorded_trajectory_x = []
        self.recorded_trajectory_y = []
        self.recorded_trajectory_figure = plt.figure(figsize=(5, 5))

        self.worker_queue = Queue()
        Thread(target=self.__run, daemon=True).start()

    def __start_recording_trajectory(self):
        with self.recorded_trajectory_lock:
            self.recorded_trajectory_timestamps = []
            self.recorded_trajectory_x = []
            self.recorded_trajectory_y = []

        self.recorded_trajectory_figure.clear()

    def __sample_trajectory(self, stop: Event):
        while True:
            x, y = self.machine.get_position()

            with self.recorded_trajectory_lock:
                self.recorded_trajectory_timestamps.append(time_ns())
                self.recorded_trajectory_x.append(x)
                self.recorded_trajectory_y.append(y)

            if stop.wait(self.recorded_trajectory_sample_interval):
                return

    def __stop_recording_trajectory(self):
        with self.recorded_trajectory_lock:
            timestamps = self.recorded_trajectory_timestamps
            x = self.recorded_trajectory_x
            y = self.recorded_trajectory_y

        timestamp = datetime.now().strftime("%Y%m%dT%H%M%S")  # noqa: DTZ005

        np.savez(
            self.dl_dir / f"gravacao-{timestamp}.npz",
            timestamp=timestamps,
            x=x,
            y=y,
        )

        ax = self.recorded_trajectory_figure.add_subplot()
        ax.axis("equal")
        ax.grid(True)
        ax.set_aspect("equal")
        ax.invert_yaxis()
        ax.plot(x, y)

        self.recorded_trajectory_figure.savefig(self.dl_dir / f"gravacao-{timestamp}.jpg")
        self.ws.emit("new_trajectory_plot", timestamp)
        self.last_trajectory_ts = timestamp

    def __step(self):
        if self.interpreter is None:
            return

        self.running = True
        try:
            if (status := self.interpreter.step()) and status is not True:
                print(f"{status}")
                self.ws.emit("warn", status)

            if self.interpreter.is_finished():
                self.interpreter = None
        finally:
            self.running = False

    def __initialize(self, gcode_src):
        self.interpreter = GcodeInterpreter(gcode_src, self.machine)
        self.pause_request = False
        self.__step()

    def __play(self):
        if self.interpreter is None:
            return

        self.__start_recording_trajectory()
        self.running = True
        self.pause_request = False

        stop_sampling = Event()
        sampler = Thread(
            target=self.__sample_trajectory, args=(stop_sampling,), daemon=True
        )
        sampler.start()
        self.recording = True

        try:
            while status := self.interpreter.step():
                if status is not True:
                    print(f"{status}")
                    self.ws.emit("warn", status)
                    break
                if self.pause_request:
                    break
        finally:
            stop_sampling.set()
            sampler.join()

            if self.interpreter is not None and self.interpreter.is_finished():
                self.interpreter = None

            self.running = False
            self.__stop_recording_trajectory()
            self.recording = False

    def __run(self):
        while True:
            action, payload = self.worker_queue.get()

            try:
                if action == "initialize":
                    self.__initialize(payload)
                elif action == "step":
                    self.__step()
                elif action == "play":
                    self.__play()
            except Exception as e:  # noqa: BLE001
                print(f"worker error: {e}")
                self.running = False
                if self.ws is not None:
                    self.ws.emit("warn", f"Erro ao executar comando: {e}")

    def is_running(self):
        return self.running

    def is_calibrated(self):
        return self.machine.is_calibrated()

    def is_trajectory_initialized(self):
        return self.interpreter is not None

    def initialize_trajectory(self, gcode_src):
        if not gcode_src:
            return

        if self.machine.encoder.acquisition_active:
            if not self.machine.m1001():
                if self.ws is not None:
                    self.ws.emit(
                        "warn",
                        "Não foi possível parar aquisição no encoder! Verifique o estado do encoder",
                    )
                return
            if self.ws is not None:
                self.ws.emit(
                    "warn",
                    "Aquisição em andamento no encoder! Ela foi finalizada para preparar a nova trajetória",
                )

        self.last_gcode = gcode_src
        self.worker_queue.put(("initialize", gcode_src))

    def reinitialize_last_trajectory(self):
        self.initialize_trajectory(self.last_gcode)

    def step(self):
        if self.interpreter is None:
            return

        self.worker_queue.put(("step", None))

    def play(self):
        if self.interpreter is None:
            return

        self.worker_queue.put(("play", None))

    def pause(self):
        self.machine.pause()
        self.pause_request = True

    def play_pause(self):
        if self.is_running():
            self.pause()
        else:
            self.play()

    def set_encoder_host(self, host):
        self.machine.encoder.host = host
        self.ws.emit("encoder_host", host)
        self.ws.emit("warn", f"IP do encoder alterado: {host}")

    def set_g0_speed(self, s):
        try:
            s = float(s)
            self.machine.g0_speed = s
            self.ws.emit("g0_speed", s)
            self.ws.emit("warn", f"Velocidade padrão alterada: {s} mm/s")

        except Exception:
            self.ws.emit("warn", f"Valor inválido para velocidade padrão: {s} mm/s")

    def get_status(self):
        return {
            "running": self.is_running(),
            "recording": self.recording,
            "gcode_loaded": self.is_trajectory_initialized(),
            "pos": self.machine.get_position(),
            "calibrated": self.is_calibrated(),
        }
