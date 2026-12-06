# Relatório RefactorAssist

## 1. Explicação (IA)
O módulo calcula o valor final de pedidos. A função proc recebe preço unitário, tipo de cliente, quantidade e estado; aplica desconto conforme o tipo (e a quantidade) e soma o frete conforme o estado (premium paga 50% do frete, vip não paga). A função rel percorre uma lista de pedidos, chama proc para cada um e monta um texto com o valor de cada pedido e o total geral.

## 2. Code smells e técnicas sugeridas (IA)

| Local | Smell | Técnica | Justificativa |
|---|---|---|---|
| proc | Função longa / alta complexidade | Extract Method | Mistura cálculo de desconto, de frete e de total em uma única função com muitos ramos. |
| proc | Código duplicado | Extract Method | A cadeia if/elif de frete por estado aparece três vezes, idêntica. |
| proc | Condicional extensa por tipo de cliente | Replace Conditional with Polymorphism (padrão Strategy) | Cada tipo de cliente tem regra própria de desconto e frete; novos tipos exigiriam editar a função. Strategy isola cada regra e permite extensão sem modificar o código existente. |
| proc / rel | Nomes pouco descritivos | Rename Variable/Function | p, t, q, e, d, f, s e i não revelam intenção. |
| proc | Números mágicos | Replace Magic Number with Constant | 0.05, 0.15, 0.25, 10, 12, 15, 25 e 0.5 estão espalhados sem significado nomeado. |
| rel | Lógica repetida | Extract Method | O ramo por tipo de cliente só varia o rótulo; basta formatar a linha uma vez. |

## 3. Métricas antes x depois (análise estática, sem IA)

| Métrica | Antes | Depois |
|---|---|---|
| Complexidade ciclomática máxima | 15 | 2 |
| Complexidade média por função | 10.0 | 1.4 |
| Números mágicos | 23 | 2 |
| Duplicação (% de linhas) | 45.2 | 0.0 |
| Nº de funções | 2 | 8 |
| Linhas de código | 62 | 51 |

## 4. Testes de caracterização: 5/9 aprovados

| Chamada | Esperado (original) | Obtido (refatorado) | Resultado |
|---|---|---|---|
| proc(100, "comum", 5, "SP") | 510 | 510.0 | FALHOU |
| proc(100, "comum", 11, "RJ") | 1060.0 | 1060.0 | OK |
| proc(100, "comum", 10, "MG") | 1012 | 1012.0 | FALHOU |
| proc(50, "premium", 10, "SP") | 455.0 | 455.0 | OK |
| proc(50, "premium", 11, "BA") | 480.0 | 480.0 | OK |
| proc(80, "vip", 3, "RJ") | 180.0 | 180.0 | OK |
| proc(30, "novo", 2, "SP") | 70 | 70.0 | FALHOU |
| proc(19.99, "comum", 12, "AM") | 252.89 | 252.89 | OK |
| rel([[100, "comum", 5, "SP"], [50, "premium", 11, "BA"], [80, "vip", 3, "RJ"], [30, "novo", 2, "SP"]]) | Cliente comum - R$ 510\nCliente premium - R$ 480.0\nCliente vip - R$ 180.0\nCliente desconhecido - R$ 70\nTOTAL: R$ 1240.0 | Cliente comum - R$ 510.0\nCliente premium - R$ 480.0\nCliente vip - R$ 180.0\nCliente desconhecido - R$ 70.0\nTOTAL: R$ 1240.0 | FALHOU |

## 5. Decisão humana

- [ ] Li a explicação e confere com a intenção do código
- [ ] Revisei as sugestões e concordo com as técnicas/padrões
- [ ] Revisei os casos de teste (faltou algum ramo ou valor-limite?)
- [ ] Aceito o código refatorado