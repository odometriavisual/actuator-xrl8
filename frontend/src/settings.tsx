import { useTrajetoria } from "./trajetoria_context";
import { socket } from "./socket";

import './settings.css'

export type SettingsArgsType = {
  lastTrajectory: string|undefined,
};

export function Settings({lastTrajectory}: SettingsArgsType) {
  const { nodes, setNodes, encoder_host, g0_speed } = useTrajetoria();

  function set_encoder_host(host: string) {
    socket.emit("set_encoder_host", host);
  }

  function set_g0_speed(s: number) {
    socket.emit("set_g0_speed", s);
  }

  function download_trajectory() {
    const data = JSON.stringify(nodes);

    const blob = new Blob([data], { type: "application/json" });
    const jsonObjectUrl = URL.createObjectURL(blob);

    const filename = `comandos de ${(new Date()).toISOString()}.json`;

    const anchorEl = document.createElement("a");
    anchorEl.href = jsonObjectUrl;
    anchorEl.download = filename;
    anchorEl.click();

    URL.revokeObjectURL(jsonObjectUrl);
  }

  async function upload_trajectory(file: File) {
    try {
      setNodes(JSON.parse(await file.text()));
    }
    catch {
      alert("Arquivo inválido!");
    }
  }

  return (
    <>
      <h2>Configurações</h2>
      <div className={"settings"}>
        <section>
          <span>Trajetória </span>

          <button onClick={download_trajectory}> Baixar <i className="bi bi-download" /> </button>

          <label>
            Carregar trajetória <i className="bi bi-upload" />
            <input type="file" accept=".json" onChange={ev => upload_trajectory((ev?.target as any)?.files[0])} />
          </label>
        </section>

        <hr/>

        <section class="subgrid2">
          <label>
            <span>IP do encoder </span>
            <input type="text" onChange={ev => set_encoder_host((ev.target as any).value)} value={encoder_host} />
          </label>

          <label>
            <span>Velocidade padrão (mm/s) </span>
            <input type="number" step="0.2" onChange={ev => set_g0_speed(parseFloat((ev.target as any).value))} value={g0_speed} />
          </label>
        </section>

        <section>
          {lastTrajectory !== undefined?
              <a class="last-trajectory" href={`/dl/gravacao-${lastTrajectory}.npz`}>
                <span>Baixar gravação da última trajetória realizada</span>
                <img src={`/dl/gravacao-${lastTrajectory}.jpg`} />
              </a>
            :
            null
          }
        </section>
      </div>
    </>
  );
}
