import "bootstrap-icons/font/bootstrap-icons.css"
import { useState, type Dispatch, type StateUpdater } from "preact/hooks";

import { socket } from './socket';
import { snap_coord, type Status } from './types.tsx';
import './manual.css'

type ManualParams = {
  status: Status,
  stepSize: number,
  setStepSize: Dispatch<StateUpdater<number>>,
  target: { x: number, y: number },
  setTarget: Dispatch<StateUpdater<{ x: number, y: number }>>,
};

export function Manual({ status, stepSize, setStepSize, target, setTarget }: ManualParams) {
  const [speed, setSpeed] = useState(10);
  
  function setTargetX(value: number) {
    setTarget(prev => { return { x: value, y: prev.y }; });
  };

  function setTargetY(value: number) {
    setTarget(prev => { return { x: prev.x, y: value }; });
  };

  function setStepSizeRound(value: number) {
    value = snap_coord(value);
    setStepSize(value);
  }

  function goto() {
    socket.emit("gcode", `G1 X${target.x} Y${target.y} S${speed}`)
  }

  function home() {
    socket.emit("gcode", "G28")
  }

  function left() {
    const x = status.pos[0] - stepSize;
    const y = status.pos[1];
    socket.emit("gcode", `G1 X${x} Y${y} S${speed}`)
  }

  function right() {
    const x = status.pos[0] + stepSize;
    const y = status.pos[1];
    socket.emit("gcode", `G1 X${x} Y${y} S${speed}`)
  }

  function up() {
    const x = status.pos[0];
    const y = status.pos[1] - stepSize;
    socket.emit("gcode", `G1 X${x} Y${y} S${speed}`)
  }

  function down() {
    const x = status.pos[0];
    const y = status.pos[1] + stepSize;
    socket.emit("gcode", `G1 X${x} Y${y} S${speed}`)
  }

  return (
    <>
      <div className="manual-controls">
        <button disabled={!status.connected || !status.calibrated || status.running} onClick={up}>
          <i class="bi bi-arrow-up"></i>
        </button>
        <button disabled={!status.connected || !status.calibrated || status.running} onClick={left}>
          <i class="bi bi-arrow-left"></i>
        </button>
        <button disabled={!status.connected || status.running} onClick={home}>
          <i class="home bi bi-house-fill"></i>
        </button>
        <button disabled={!status.connected || !status.calibrated || status.running} onClick={right}>
          <i class="bi bi-arrow-right"></i>
        </button>
        <button disabled={!status.connected || !status.calibrated || status.running} onClick={down}>
          <i class="bi bi-arrow-down"></i>
        </button>
      </div>

      <div className="manual-settings">
        <label className="manual-multiplier">
          <span>Tamanho do passo (mm):</span>
          <input type="number" step="0.2" value={stepSize} onChange={(e: any) => setStepSizeRound(parseFloat(e.target.value))} />
        </label>
        <label className="manual-speed">
          <span>Velocidade (mm/s):</span>
          <input type="number" step="0.2" value={speed} onChange={(e: any) => setSpeed(parseFloat(e.target.value))} />
        </label>
        <label className="manual-goto">
          <input type="number" step="0.2" placeholder="x" value={target.x} onChange={(e: any) => setTargetX(parseFloat(e.target.value))}></input>
          <input type="number" step="0.2" placeholder="y" value={target.y} onSubmit={console.log} onChange={(e: any) => setTargetY(parseFloat(e.target.value))}></input>
          <button onClick={() => goto()}>Go to</button>
        </label>
      </div>
    </>
  );
}
