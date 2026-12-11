import { useEffect, useState } from "react";
import Grafico from "./Grafico.jsx";
import { formatarData, pct, reais, simular } from "./formato.js";

// Na AWS a URL vem do build (VITE_API_URL). No `npm run dev` sem .env.local, usa o servidor local (local/servidor.py).
const API_URL =
  import.meta.env.VITE_API_URL || (import.meta.env.DEV ? "http://127.0.0.1:8787/acoes" : "");

const PERIODOS = [
  { dias: 30, rotulo: "1 mês" },
  { dias: 90, rotulo: "3 meses" },
  { dias: 180, rotulo: "6 meses" },
  { dias: 365, rotulo: "1 ano" },
];

function Variacao({ valor }) {
  const classe = valor > 0 ? "alta" : valor < 0 ? "queda" : "neutra";
  return <span className={classe}>{pct(valor)}</span>;
}

// Transforma o histórico em "quanto % subiu desde o primeiro dia", para comparar ações de preços diferentes
function emPercentual(historico) {
  if (!historico.length) return [];
  const inicio = historico[0].fechamento;
  return historico.map((h) => ({ data: h.data, valor: (h.fechamento / inicio - 1) * 100 }));
}

export default function App() {
  const [dias, setDias] = useState(90);
  const [valor, setValor] = useState(1000);
  const [modo, setModo] = useState("preco");
  const [dados, setDados] = useState(null);
  const [selecionada, setSelecionada] = useState("BPAC11");
  const [erro, setErro] = useState("");
  const [carregando, setCarregando] = useState(false);

  useEffect(() => {
    if (!API_URL) {
      setErro("Defina VITE_API_URL no arquivo frontend/.env.local");
      return;
    }
    setCarregando(true);
    setErro("");
    fetch(`${API_URL}?dias=${dias}`)
      .then(async (resp) => {
        const corpo = await resp.json();
        if (!resp.ok) throw new Error(corpo.erro || `Erro ${resp.status}`);
        setDados(corpo);
      })
      .catch((e) =>
        setErro(
          e.message === "Failed to fetch"
            ? `Não consegui falar com a API (${API_URL}). Se estiver rodando sem AWS, inicie o servidor local: python local/servidor.py`
            : e.message
        )
      )
      .finally(() => setCarregando(false));
  }, [dias]);

  const acoes = (dados?.acoes ?? []).filter((a) => a.ultimo);
  const atual = acoes.find((a) => a.ticker === selecionada) ?? acoes[0];
  const referencia = acoes.find((a) => a.ticker === dados?.referencia);
  const investido = Number(valor) > 0 ? Number(valor) : 0;
  const ehReferencia = atual && referencia && atual.ticker === referencia.ticker;

  const series =
    atual && modo === "comparar" && referencia && !ehReferencia
      ? [
          { nome: atual.ticker, classe: "s1", pontos: emPercentual(atual.historico) },
          { nome: "Ibovespa", classe: "s2", pontos: emPercentual(referencia.historico) },
        ]
      : atual
      ? [{ nome: atual.ticker, classe: "s1", pontos: atual.historico.map((h) => ({ data: h.data, valor: h.fechamento })) }]
      : [];

  return (
    <main>
      <h1>Ações da B3</h1>
      <p className="sub">
        Fechamento diário das principais ações, a partir do arquivo oficial de cotações da B3, atualizado todo dia útil.
      </p>

      <div className="controles">
        <label>
          Simular investimento de R$
          <input type="number" min="0" step="100" value={valor} onChange={(e) => setValor(e.target.value)} />
        </label>
        <div className="abas">
          {PERIODOS.map((p) => (
            <button key={p.dias} className={p.dias === dias ? "ativa" : ""} onClick={() => setDias(p.dias)}>
              {p.rotulo}
            </button>
          ))}
        </div>
      </div>

      {erro && <p className="erro">{erro}</p>}
      {carregando && <p className="carregando">Carregando cotações...</p>}
      {dados && acoes.length === 0 && !carregando && (
        <p className="erro">Ainda não há cotações gravadas. Rode a carga histórica (backfill) primeiro.</p>
      )}

      {atual && (
        <section className="cartao">
          <div className="cabecalho">
            <div>
              <h2>
                {atual.nome} <span className="codigo">{atual.ticker}</span>
              </h2>
              <p className="destaque">
                {reais(atual.ultimo.fechamento)} <Variacao valor={atual.variacao_dia_pct} />
              </p>
              <p className="detalhe">
                Fechamento de {formatarData(atual.ultimo.data)} · mín. {reais(atual.ultimo.minima)} · máx.{" "}
                {reais(atual.ultimo.maxima)}
              </p>
            </div>
            <div className="simulacao">
              <span>
                {reais(investido)} investidos em {formatarData(atual.historico[0].data)} viraram
              </span>
              <strong>{reais(simular(investido, atual.historico) ?? investido)}</strong>
              {referencia && !ehReferencia && (
                <span>no Ibovespa: {reais(simular(investido, referencia.historico) ?? investido)}</span>
              )}
            </div>
          </div>

          <div className="metricas">
            <div>
              <span>No período</span>
              <Variacao valor={atual.variacao_periodo_pct} />
            </div>
            {referencia && !ehReferencia && (
              <div>
                <span>Ibovespa no período</span>
                <Variacao valor={referencia.variacao_periodo_pct} />
              </div>
            )}
            <div title="Quanto o preço oscila, em termos anuais. Quanto maior, mais arriscado.">
              <span>Volatilidade (ano)</span>
              <strong>{pct(atual.volatilidade_anual_pct).replace("+", "")}</strong>
            </div>
            <div title="Maior queda de um pico até um fundo dentro do período.">
              <span>Maior queda</span>
              <Variacao valor={atual.maior_queda_pct} />
            </div>
          </div>

          {!ehReferencia && (
            <div className="abas modo">
              <button className={modo === "preco" ? "ativa" : ""} onClick={() => setModo("preco")}>
                Preço
              </button>
              <button className={modo === "comparar" ? "ativa" : ""} onClick={() => setModo("comparar")}>
                Comparar com Ibovespa
              </button>
            </div>
          )}

          <Grafico
            series={series}
            formatar={series.length > 1 ? pct : (v) => reais(v)}
            descricao={`Evolução de ${atual.ticker} no período: ${pct(atual.variacao_periodo_pct)}`}
          />
        </section>
      )}

      {acoes.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>Ação</th>
              <th>Fechamento</th>
              <th>Dia</th>
              <th>Período</th>
              <th>Volatilidade</th>
              <th>Maior queda</th>
              <th>{reais(investido, 0)} viraram</th>
            </tr>
          </thead>
          <tbody>
            {acoes.map((a) => (
              <tr
                key={a.ticker}
                className={`${a.ticker === atual?.ticker ? "selecionada" : ""} ${a.ticker === dados.referencia ? "referencia" : ""}`}
                onClick={() => setSelecionada(a.ticker)}
              >
                <td>
                  <strong>{a.ticker}</strong> <span className="nome">{a.nome}</span>
                </td>
                <td>{reais(a.ultimo.fechamento)}</td>
                <td><Variacao valor={a.variacao_dia_pct} /></td>
                <td><Variacao valor={a.variacao_periodo_pct} /></td>
                <td>{pct(a.volatilidade_anual_pct).replace("+", "")}</td>
                <td><Variacao valor={a.maior_queda_pct} /></td>
                <td><strong>{reais(simular(investido, a.historico) ?? investido)}</strong></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <p className="nota">
        Clique numa ação para ver o gráfico. Preços de fechamento sem ajuste por dividendos, desdobramentos ou
        grupamentos, por isso a simulação é aproximada. Este site mostra dados históricos e não é recomendação de
        investimento.
      </p>
    </main>
  );
}
