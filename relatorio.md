# Relatório RefactorAssist

## 1. Explicação (IA)
O código realiza o cálculo do valor final de compras com base no preço unitário, quantidade, tipo de cliente (comum, premium, vip ou outros) e estado de entrega (SP, RJ, MG ou outros), aplicando percentuais de desconto e taxas de frete específicos. Adicionalmente, gera um relatório em texto listando os totais individuais formatados de cada cliente e a soma geral.

## 2. Code smells e técnicas sugeridas (IA)

| Local | Smell | Técnica | Justificativa |
|---|---|---|---|
| proc | Duplicate Code | Extract Method | A lógica de determinação do valor do frete por estado é repetida de forma quase idêntica em múltiplos blocos condicionais. |
| proc | Magic Numbers | Replace Magic Number with Constant | Valores numéricos de taxas de frete (10, 15, 12, 25) e percentuais de desconto (0.05, 0.10, 0.15, 0.25, 0.5) estão hardcoded no fluxo do código. |
| proc e rel | Uninformative Names | Rename | Parâmetros e variáveis utilizam nomes extremamente curtos e opacos como p, t, q, e, s, v, d, f, dificultando a leitura e manutenção. |

## 3. Métricas antes x depois (análise estática, sem IA)

| Métrica | Antes | Depois |
|---|---|---|
| Complexidade ciclomática máxima | 15 | 6 |
| Complexidade média por função | 10.0 | 2.6 |
| Números mágicos | 23 | 11 |
| Duplicação (% de linhas) | 45.2 | 0.0 |
| Nº de funções | 2 | 5 |
| Linhas de código | 62 | 52 |

## 4. Testes de caracterização: 7/7 aprovados

| Chamada | Esperado (original) | Obtido (refatorado) | Resultado |
|---|---|---|---|
| proc(100.0, "comum", 5, "SP") | 510.0 | 510.0 | OK |
| proc(100.0, "comum", 15, "RJ") | 1440.0 | 1440.0 | OK |
| proc(100.0, "premium", 5, "MG") | 456.0 | 456.0 | OK |
| proc(100.0, "premium", 12, "RS") | 1032.5 | 1032.5 | OK |
| proc(100.0, "vip", 5, "SP") | 375.0 | 375.0 | OK |
| proc(100.0, "outro", 5, "RJ") | 515.0 | 515.0 | OK |
| rel([[100.0, "comum", 5, "SP"], [200.0, "premium", 12, "RJ"], [50.0, "vip", 2, "MG"], [10.0, "desconhecido", 1, "PR"]]) | Cliente comum - R$ 510.0\nCliente premium - R$ 2047.5\nCliente vip - R$ 75.0\nCliente desconhecido - R$ 35.0\nTOTAL: R$ 2667.5 | Cliente comum - R$ 510.0\nCliente premium - R$ 2047.5\nCliente vip - R$ 75.0\nCliente desconhecido - R$ 35.0\nTOTAL: R$ 2667.5 | OK |

## 5. Decisão humana

- [ ] Li a explicação e confere com a intenção do código
- [ ] Revisei as sugestões e concordo com as técnicas/padrões
- [ ] Revisei os casos de teste (faltou algum ramo ou valor-limite?)
- [ ] Aceito o código refatorado