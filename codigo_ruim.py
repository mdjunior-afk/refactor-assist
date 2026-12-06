def proc(p, t, q, e):
    if t == "comum":
        if q > 10:
            d = p * q * 0.05
        else:
            d = 0
        tot = p * q - d
        if e == "SP":
            f = 10
        elif e == "RJ":
            f = 15
        elif e == "MG":
            f = 12
        else:
            f = 25
        tot = tot + f
    elif t == "premium":
        if q > 10:
            d = p * q * 0.15
        else:
            d = p * q * 0.10
        tot = p * q - d
        if e == "SP":
            f = 10
        elif e == "RJ":
            f = 15
        elif e == "MG":
            f = 12
        else:
            f = 25
        tot = tot + f * 0.5
    elif t == "vip":
        d = p * q * 0.25
        tot = p * q - d
    else:
        tot = p * q
        if e == "SP":
            f = 10
        elif e == "RJ":
            f = 15
        elif e == "MG":
            f = 12
        else:
            f = 25
        tot = tot + f
    return round(tot, 2)


def rel(itens):
    s = ""
    soma = 0
    for i in itens:
        v = proc(i[0], i[1], i[2], i[3])
        soma = soma + v
        if i[1] == "comum":
            s = s + "Cliente comum - R$ " + str(v) + "\n"
        elif i[1] == "premium":
            s = s + "Cliente premium - R$ " + str(v) + "\n"
        elif i[1] == "vip":
            s = s + "Cliente vip - R$ " + str(v) + "\n"
        else:
            s = s + "Cliente desconhecido - R$ " + str(v) + "\n"
    s = s + "TOTAL: R$ " + str(round(soma, 2))
    return s
