from datetime import datetime
from pathlib import Path
from threading import Event, Thread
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
    def __init__(self, dl_dir):
        Flask.__init__(
            self,
            __name__,
            static_url_path="/assets",
            static_folder="../frontend/dist/assets",
        )

        self.dl_dir = Path(dl_dir)
        if not self.dl_dir.is_dir():
            self.dl_dir.mkdir()

        self.ws = None
        self.last_trajectory_ts = None

        self.machine = GcodeMachine()
        self.interpreter = None
        self.running = False
        self.last_gcode = None
        self.pause_request = False

        self.trajectory_timestamps = []
        self.trajectory_x = []
        self.trajectory_y = []
        self.trajectory_figure = plt.figure(figsize=(5, 5))

        self.play_event = Event()
        self.play_event.clear()
        Thread(target=self.__run, daemon=True).start()

    def __start_recording_trajectory(self):
        self.trajectory_timestamps = []
        self.trajectory_x = []
        self.trajectory_y = []
        self.trajectory_figure.clear()

    def __append_to_trajectory(self, ts, x, y):
        self.trajectory_timestamps.append(ts)
        self.trajectory_x.append(x)
        self.trajectory_y.append(y)

    def __stop_recording_trajectory(self):
        timestamp = datetime.now().strftime("%Y%m%dT%H%M%S")  # noqa: DTZ005

        np.savez(
            self.dl_dir / f"gravacao-{timestamp}.npz",
            timestamp=self.trajectory_timestamps,
            x=self.trajectory_x,
            y=self.trajectory_y,
        )

        ax = self.trajectory_figure.add_subplot()
        ax.axis("equal")
        ax.grid(True)
        ax.set_aspect("equal")
        ax.invert_yaxis()

        min_len = min(len(self.trajectory_x), len(self.trajectory_y))
        ax.plot(self.trajectory_x[:min_len], self.trajectory_y[:min_len])

        self.trajectory_figure.savefig(self.dl_dir / f"gravacao-{timestamp}.jpg")
        self.ws.emit("new_trajectory_plot", timestamp)
        self.last_trajectory_ts = timestamp

    def __run(self):
        while True:
            self.play_event.wait()
            self.play_event.clear()

            if self.interpreter is not None:
                self.__start_recording_trajectory()
                self.running = True
                self.pause_request = False

                while status := self.interpreter.step():
                    if status is not True:
                        print(f"{status}")
                        self.ws.emit("warn", status)
                        break
                    if self.pause_request:
                        break

                if self.interpreter.is_finished():
                    self.interpreter = None

                self.__stop_recording_trajectory()
                self.running = False

    def is_running(self):
        return self.running

    def is_calibrated(self):
        return self.machine.is_calibrated()

    def is_trajectory_initialized(self):
        return self.interpreter is not None

    def initialize_trajectory(self, gcode_src):
        self.running = True
        self.interpreter = GcodeInterpreter(gcode_src, self.machine)
        self.interpreter.step()
        self.running = False
        self.last_gcode = gcode_src
        self.pause_request = False

    def reinitialize_last_trajectory(self):
        self.initialize_trajectory(self.last_gcode)

    def step(self):
        self.running = True

        if (status := self.interpreter.step()) and status is not True:
            print(f"{status}")
            self.ws.emit("warn", status)

        if self.interpreter.is_finished():
            self.interpreter = None
        self.running = False

    def play(self):
        self.play_event.set()

    def pause(self):
        self.play_event.clear()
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
        pos = self.machine.get_position()
        self.__append_to_trajectory(time_ns(), *pos)

        return {
            "running": self.is_running(),
            "gcode_loaded": self.is_trajectory_initialized(),
            "pos": pos,
            "calibrated": self.is_calibrated(),
        }
