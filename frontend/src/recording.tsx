import type { Status } from "./types.tsx";

import './recording.css'

export type RecordingArgs = {
  status: Status,
  lastTrajectory: string | null | undefined,
}

export function Recording({ status, lastTrajectory }: RecordingArgs) {
  function download_recording() {
    if (!lastTrajectory) return;

    const anchor = document.createElement("a");
    anchor.href = `/dl/gravacao-${lastTrajectory}.npz`;
    anchor.download = `gravacao-${lastTrajectory}.npz`;
    anchor.click();
  }

  if (status.recording ?? status.running) {
    return (
      <div className="recording recording-recording">
        <span className="recording-status">Gravando trajetória...</span>
      </div>
    );
  }

  if (!lastTrajectory) {
    return (
      <div className="recording recording-none">
        <span className="recording-status">Nenhuma trajetória gravada ainda</span>
      </div>
    );
  }

  return (
    <div className="recording recording-recorded">
      <span className="recording-status">Última trajetória gravada!</span>
      <button className="recording-download" onClick={download_recording}>
        Download <i className="bi bi-download" />
      </button>
      <div className="recording-preview">
        <span>Visualização da trajetória gravada</span>
        <img src={`/dl/gravacao-${lastTrajectory}.jpg`} alt="Recorded trajectory preview" />
      </div>
    </div>
  );
}
