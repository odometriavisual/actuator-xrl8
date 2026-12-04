from argparse import ArgumentParser
from threading import Thread
from time import sleep

from flask import send_from_directory
from flask_socketio import SocketIO

try:
    from actuator_xrl8.button import start_button_thread
except RuntimeError:

    def start_button_thread(app):
        pass


from actuator_xrl8.actuator_app import ActuatorApp


def main():
    parser = ArgumentParser()
    parser.add_argument(
        "-d", "--debug",
        action="store_true"
    )
    args = parser.parse_args()

    app = ActuatorApp(dl_dir="/tmp/dl/" if args.debug else "/home/pi/dl")

    ws = SocketIO(app, cors_allowed_origins="*")
    app.ws = ws

    @app.route("/")
    def index():
        return send_from_directory("../frontend/dist", "index.html")

    @app.route("/dl/<file>")
    def img(file):
        return send_from_directory(app.dl_dir, file)

    @ws.on("connect")
    def connect():
        ws.emit("status", app.get_status())
        ws.emit("encoder_host", app.machine.encoder.host)
        ws.emit("new_trajectory_plot", app.last_trajectory_ts)

    @ws.on("gcode")
    def gcode(gcode_src):
        app.initialize_trajectory(gcode_src)

    @ws.on("step")
    def step():
        app.step()

    @ws.on("play")
    def play():
        app.play()

    @ws.on("pause")
    def pause():
        app.pause()

    @ws.on("shutdown")
    def shutdown():
        import os

        os.system("sudo shutdown now -P")

    @ws.on("set_encoder_host")
    def set_encoder_host(host):
        app.set_encoder_host(host)

    @ws.on("set_g0_speed")
    def set_g0_speed(s):
        app.set_g0_speed(s)

    def send_status():
        last_status = app.get_status()

        while True:
            status = app.get_status()

            if last_status != status:
                ws.emit("status", status)
                last_status = status

            sleep(1 / 100)

    Thread(target=send_status, daemon=True).start()
    start_button_thread(app)
    ws.run(app, allow_unsafe_werkzeug=True, host="0.0.0.0", port=8080)


if __name__ == "__main__":
    main()
