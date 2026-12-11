import { useState } from "react";
import { formatarData } from "./formato.js";

// Gráfico de linhas em SVG, sem biblioteca externa. Aceita uma ou mais séries com as mesmas datas.
// series = [{ nome, classe, pontos: [{ data, valor }] }]; formatar = como mostrar os valores no eixo e na dica.
const LARGURA = 640;
const ALTURA = 260;
const MARGEM = { esq: 70, dir: 16, topo: 34, base: 28 };

export default function Grafico({ series, formatar, descricao }) {
  const [foco, setFoco] = useState(null);
  const base = series[0].pontos;

  if (base.length < 2) {
    return <p className="detalhe">Poucos dados para o gráfico neste período.</p>;
  }

  const todos = series.flatMap((s) => s.pontos.map((p) => p.valor));
  const min = Math.min(...todos);
  const max = Math.max(...todos);
  const faixa = max - min || 1; // evita divisão por zero quando o valor não mudou

  // Cada série é posicionada pela data, para continuar alinhada se faltar algum dia numa delas
  const indice = new Map(base.map((p, i) => [p.data, i]));
  const largUtil = LARGURA - MARGEM.esq - MARGEM.dir;
  const altUtil = ALTURA - MARGEM.topo - MARGEM.base;
  const x = (i) => MARGEM.esq + (i / (base.length - 1)) * largUtil;
  const y = (v) => MARGEM.topo + (1 - (v - min) / faixa) * altUtil;

  function aoMover(e) {
    const caixa = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - caixa.left) / caixa.width) * LARGURA;
    const i = Math.round(((px - MARGEM.esq) / largUtil) * (base.length - 1));
    setFoco(Math.max(0, Math.min(base.length - 1, i)));
  }

  const dataFoco = foco !== null ? base[foco].data : null;

  return (
    <svg
      viewBox={`0 0 ${LARGURA} ${ALTURA}`}
      className="grafico"
      role="img"
      aria-label={descricao}
      onMouseMove={aoMover}
      onMouseLeave={() => setFoco(null)}
    >
      {[max, (max + min) / 2, min].map((v) => (
        <g key={v}>
          <line x1={MARGEM.esq} x2={LARGURA - MARGEM.dir} y1={y(v)} y2={y(v)} className="guia" />
          <text x={MARGEM.esq - 8} y={y(v) + 4} textAnchor="end">{formatar(v)}</text>
        </g>
      ))}
      <text x={MARGEM.esq} y={ALTURA - 8}>{formatarData(base[0].data)}</text>
      <text x={LARGURA - MARGEM.dir} y={ALTURA - 8} textAnchor="end">{formatarData(base.at(-1).data)}</text>

      {series.map((s) => (
        <polyline
          key={s.nome}
          className={`linha ${s.classe}`}
          points={s.pontos
            .filter((p) => indice.has(p.data))
            .map((p) => `${x(indice.get(p.data))},${y(p.valor)}`)
            .join(" ")}
        />
      ))}

      {dataFoco && (
        <g>
          <line x1={x(foco)} x2={x(foco)} y1={MARGEM.topo} y2={MARGEM.topo + altUtil} className="cursor" />
          {series.map((s) => {
            const ponto = s.pontos.find((p) => p.data === dataFoco);
            return ponto ? (
              <circle key={s.nome} cx={x(foco)} cy={y(ponto.valor)} r="4" className={`ponto ${s.classe}`} />
            ) : null;
          })}
          <text x={MARGEM.esq} y={16} className="dica">
            {formatarData(dataFoco)}
            {series.map((s) => {
              const ponto = s.pontos.find((p) => p.data === dataFoco);
              return ponto ? (
                <tspan key={s.nome} className={s.classe}>{`   ${s.nome}: ${formatar(ponto.valor)}`}</tspan>
              ) : null;
            })}
          </text>
        </g>
      )}
    </svg>
  );
}
