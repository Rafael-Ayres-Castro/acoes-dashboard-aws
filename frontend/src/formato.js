// Funções de formatação usadas pela tabela, pelo cartão e pelo gráfico

export function reais(valor, casas = 2) {
  return valor.toLocaleString("pt-BR", {
    style: "currency",
    currency: "BRL",
    minimumFractionDigits: casas,
    maximumFractionDigits: casas,
  });
}

// 5.234 -> "+5,23%"
export function pct(valor) {
  if (valor === null || valor === undefined) return "—";
  const sinal = valor > 0 ? "+" : "";
  return `${sinal}${valor.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}%`;
}

export function formatarData(iso) {
  const [a, m, d] = iso.split("-");
  return `${d}/${m}/${a}`;
}

// Quanto viraria um valor investido no primeiro fechamento do histórico, vendendo no último
export function simular(valor, historico) {
  if (!historico || historico.length < 2) return null;
  return (valor * historico.at(-1).fechamento) / historico[0].fechamento;
}
