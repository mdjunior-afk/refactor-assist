FRETE_POR_ESTADO = {
    "SP": 10.0,
    "RJ": 15.0,
    "MG": 12.0
}
FRETE_PADRAO = 25.0


def _obter_frete_base(estado: str) -> float:
    return FRETE_POR_ESTADO.get(estado, FRETE_PADRAO)


def _calcular_frete(estado: str, tipo_cliente: str) -> float:
    if tipo_cliente == "vip":
        return 0.0
    frete_base = _obter_frete_base(estado)
    if tipo_cliente == "premium":
        return frete_base * 0.5
    return frete_base


def _calcular_desconto(preco: float, quantidade: int, tipo_cliente: str) -> float:
    valor_bruto = preco * quantidade
    if tipo_cliente == "comum":
        taxa = 0.05 if quantidade > 10 else 0.0
    elif tipo_cliente == "premium":
        taxa = 0.15 if quantidade > 10 else 0.10
    elif tipo_cliente == "vip":
        taxa = 0.25
    else:
        taxa = 0.0
    return valor_bruto * taxa


def proc(p, t, q, e):
    preco = p
    tipo_cliente = t
    quantidade = q
    estado = e

    valor_bruto = preco * quantidade
    desconto = _calcular_desconto(preco, quantidade, tipo_cliente)
    frete = _calcular_frete(estado, tipo_cliente)

    total = valor_bruto - desconto + frete
    return round(total, 2)


def rel(itens):
    rotulos_cliente = {
        "comum": "Cliente comum",
        "premium": "Cliente premium",
        "vip": "Cliente vip"
    }
    linhas = []
    soma_total = 0.0

    for item in itens:
        preco, tipo, quantidade, estado = item[0], item[1], item[2], item[3]
        valor = proc(preco, tipo, quantidade, estado)
        soma_total += valor

        rotulo = rotulos_cliente.get(tipo, "Cliente desconhecido")
        linhas.append(f"{rotulo} - R$ {valor}")

    linhas.append(f"TOTAL: R$ {round(soma_total, 2)}")
    return "\n".join(linhas)
