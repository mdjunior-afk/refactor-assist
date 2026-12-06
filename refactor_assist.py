#!/usr/bin/env python3
"""
RefactorAssist - PoC de assistente de refatoração assistida por IA.

Uso:
    python refactor_assist.py codigo_ruim.py --demo     # sem API (resposta pré-gravada)
    python refactor_assist.py codigo_ruim.py --provedor gemini     # Gemini (GEMINI_API_KEY, tem camada gratuita)
    python refactor_assist.py codigo_ruim.py --provedor anthropic  # Claude (ANTHROPIC_API_KEY, pago)

Fluxo:
  1. [SEM IA] Métricas do código original (análise estática com ast)
  2. [COM IA] LLM explica, detecta smells, sugere refatoração e propõe casos de teste
  3. [SEM IA] Testes de caracterização: saídas esperadas vêm da EXECUÇÃO do código original
  4. [SEM IA] Executa o código refatorado, compara saídas e recalcula métricas
  5. Relatório para revisão humana
"""
import argparse
import ast
import json
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# Modelos padrão por provedor. Confira o nome atual na documentação/AI Studio e,
# se precisar, troque com a variável de ambiente REFACTORASSIST_MODELO.
MODELOS_PADRAO = {"gemini": "gemini-3.8-flash", "anthropic": "claude-sonnet-5-5"}
# O Gemini tenta estes modelos em ordem, até um responder. Para usar só um (ou outra lista),
# defina REFACTORASSIST_MODELO="modelo1,modelo2,...".
MODELOS_GEMINI_FALLBACK = [
    "gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash",
    "gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash",
]
TENTATIVAS_POR_MODELO = 2     # repete o mesmo modelo em caso de 503/429 antes de trocar
ESPERA_ENTRE_TENTATIVAS = 4   # segundos
LIMITE_COMPLEXIDADE = 10  # configurável: acima disso a função é sinalizada


# ---------------------------------------------------------------- 1. MÉTRICAS
def complexidade_ciclomatica(no):
    c = 1
    for n in ast.walk(no):
        if isinstance(n, (ast.If, ast.For, ast.While, ast.IfExp, ast.ExceptHandler)):
            c += 1
        elif isinstance(n, ast.BoolOp):
            c += len(n.values) - 1
        elif isinstance(n, ast.comprehension):
            c += len(n.ifs) + 1
    return c


def numeros_magicos(no):
    return sum(
        1 for n in ast.walk(no)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float))
        and not isinstance(n.value, bool) and n.value not in (0, 1, -1)
    )


def duplicacao(codigo, janela=3):
    """% de linhas pertencentes a blocos de `janela` linhas repetidos."""
    linhas = [l.strip() for l in codigo.splitlines() if l.strip() and not l.strip().startswith("#")]
    vistos, marcadas = {}, set()
    for i in range(len(linhas) - janela + 1):
        bloco = tuple(linhas[i:i + janela])
        if bloco in vistos:
            marcadas.update(range(i, i + janela))
            marcadas.update(range(vistos[bloco], vistos[bloco] + janela))
        else:
            vistos[bloco] = i
    return round(100 * len(marcadas) / max(len(linhas), 1), 1)


def calcular_metricas(codigo):
    arvore = ast.parse(codigo)
    funcoes = []
    for n in ast.walk(arvore):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            funcoes.append({
                "nome": n.name,
                "linhas": n.end_lineno - n.lineno + 1,
                "complexidade": complexidade_ciclomatica(n),
                "num_magicos": numeros_magicos(n),
                "parametros": len(n.args.args),
            })
    cxs = [f["complexidade"] for f in funcoes] or [0]
    return {
        "funcoes": funcoes,
        "total_funcoes": len(funcoes),
        "complexidade_max": max(cxs),
        "complexidade_media": round(sum(cxs) / len(cxs), 1),
        "numeros_magicos": sum(f["num_magicos"] for f in funcoes) + numeros_magicos_modulo(arvore),
        "duplicacao_pct": duplicacao(codigo),
        "linhas_codigo": len([l for l in codigo.splitlines() if l.strip()]),
        "acima_do_limite": [f["nome"] for f in funcoes if f["complexidade"] > LIMITE_COMPLEXIDADE],
    }


def numeros_magicos_modulo(arvore):
    """Constantes numéricas fora de funções (atribuições de módulo)."""
    total = 0
    for n in arvore.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if isinstance(n, ast.Assign) and all(
                isinstance(t, ast.Name) and t.id.isupper() for t in n.targets):
            continue  # constante nomeada: é a correção, não o problema
        total += numeros_magicos(n)
    return total


# ------------------------------------------------------------------ 2. IA (LLM)
PROMPT_SISTEMA = """Você é um assistente de refatoração para Engenharia de Software.
Responda APENAS com JSON válido, sem texto fora do JSON, com as chaves:
- "explicacao": o que o código faz, em português claro, para quem não o escreveu.
- "smells": lista de {"local","smell","tecnica","justificativa"}. Use o vocabulário do
  catálogo de Fowler (Extract Method, Rename, Replace Magic Number with Constant,
  Replace Conditional with Polymorphism...). Só cite padrão de projeto (Strategy,
  Template Method...) se houver justificativa concreta; evite over-engineering.
- "codigo_refatorado": código Python completo, com o MESMO comportamento externo.
- "casos_de_teste": lista de {"original","refatorada","args"} (args é uma lista JSON de
  argumentos posicionais), cobrindo ramos e valores-limite. NÃO inclua saídas esperadas.
Não invente comportamento: se algo for ambíguo, preserve o que o código original faz."""


def montar_mensagem(codigo, metricas):
    return (f"MÉTRICAS (análise estática):\n{json.dumps(metricas, ensure_ascii=False, indent=2)}\n\n"
            f"CÓDIGO:\n```python\n{codigo}\n```")


def limpar_json(texto):
    texto = texto.strip()
    if texto.startswith("```"):
        texto = texto.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(texto)


def consultar_llm(codigo, metricas, provedor):
    modelo = os.environ.get("REFACTORASSIST_MODELO", MODELOS_PADRAO[provedor])
    mensagem = montar_mensagem(codigo, metricas)

    if provedor == "gemini":
        try:
            from google import genai
            from google.genai import types
        except ImportError:
            sys.exit("Instale o SDK: pip install google-genai (ou use --demo)")
        if not os.environ.get("GEMINI_API_KEY"):
            sys.exit("Defina GEMINI_API_KEY (chave gratuita em aistudio.google.com/apikey)")
        cliente = genai.Client()
        env = os.environ.get("REFACTORASSIST_MODELO")
        lista = [m.strip() for m in env.split(",") if m.strip()] if env else MODELOS_GEMINI_FALLBACK
        config = types.GenerateContentConfig(
            system_instruction=PROMPT_SISTEMA, response_mime_type="application/json")
        falhas = []
        for nome in lista:
            for tentativa in range(1, TENTATIVAS_POR_MODELO + 1):
                try:
                    print(f"      tentando {nome} (tentativa {tentativa})...")
                    resp = cliente.models.generate_content(
                        model=nome, contents=mensagem, config=config)
                    resultado = limpar_json(resp.text)
                    print(f"      OK com o modelo {nome}")
                    return resultado
                except json.JSONDecodeError:
                    falhas.append((nome, "resposta não era JSON válido"))
                    print("      resposta não era JSON válido; próximo modelo")
                    break
                except Exception as e:
                    msg = str(e)
                    falhas.append((nome, msg[:120]))
                    temporario = any(c in msg for c in ("503", "429", "UNAVAILABLE", "RESOURCE_EXHAUSTED"))
                    if temporario and tentativa < TENTATIVAS_POR_MODELO:
                        print(f"      indisponível/limite; aguardando {ESPERA_ENTRE_TENTATIVAS}s...")
                        time.sleep(ESPERA_ENTRE_TENTATIVAS)
                        continue
                    print(f"      falhou ({msg[:70]}...); próximo modelo")
                    break
        detalhes = "\n".join(f"  - {n}: {m}" for n, m in falhas)
        sys.exit(f"Nenhum modelo Gemini respondeu:\n{detalhes}\n"
                 "Tente de novo mais tarde, confira os nomes no AI Studio ou use --resposta.")

    try:
        import anthropic
    except ImportError:
        sys.exit("Instale o SDK: pip install anthropic (ou use --demo)")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("Defina ANTHROPIC_API_KEY (ou use --demo)")
    msg = anthropic.Anthropic().messages.create(
        model=modelo, max_tokens=8000, system=PROMPT_SISTEMA,
        messages=[{"role": "user", "content": mensagem}],
    )
    return limpar_json("".join(b.text for b in msg.content if b.type == "text"))


# ------------------------------------------- 3 e 4. TESTES DE CARACTERIZAÇÃO
def carregar(codigo):
    ns = {}
    exec(compile(codigo, "<codigo>", "exec"), ns)  # ATENÇÃO: executar só em ambiente isolado
    return ns


def executar_testes(codigo_orig, codigo_ref, casos):
    orig, ref = carregar(codigo_orig), carregar(codigo_ref)
    resultados = []
    for c in casos:
        esperado = erro = obtido = None
        try:
            esperado = orig[c["original"]](*c["args"])      # comportamento REAL do original
        except Exception as e:
            esperado = f"EXCEÇÃO {type(e).__name__}"
        try:
            obtido = ref[c["refatorada"]](*c["args"])
        except Exception as e:
            obtido = f"EXCEÇÃO {type(e).__name__}"
        resultados.append({**c, "esperado": esperado, "obtido": obtido, "ok": repr(esperado) == repr(obtido)})
    return resultados


# --------------------------------------------------------------- 5. RELATÓRIO
def relatorio(resp, m_ant, m_dep, testes):
    aprov = sum(t["ok"] for t in testes)
    L = ["# Relatório RefactorAssist", "", "## 1. Explicação (IA)", resp["explicacao"], "",
         "## 2. Code smells e técnicas sugeridas (IA)", "",
         "| Local | Smell | Técnica | Justificativa |", "|---|---|---|---|"]
    for s in resp["smells"]:
        L.append(f"| {s['local']} | {s['smell']} | {s['tecnica']} | {s['justificativa']} |")
    L += ["", "## 3. Métricas antes x depois (análise estática, sem IA)", "",
          "| Métrica | Antes | Depois |", "|---|---|---|"]
    for chave, rot in [("complexidade_max", "Complexidade ciclomática máxima"),
                       ("complexidade_media", "Complexidade média por função"),
                       ("numeros_magicos", "Números mágicos"),
                       ("duplicacao_pct", "Duplicação (% de linhas)"),
                       ("total_funcoes", "Nº de funções"),
                       ("linhas_codigo", "Linhas de código")]:
        L.append(f"| {rot} | {m_ant[chave]} | {m_dep[chave]} |")
    L += ["", f"## 4. Testes de caracterização: {aprov}/{len(testes)} aprovados", "",
          "| Chamada | Esperado (original) | Obtido (refatorado) | Resultado |", "|---|---|---|---|"]
    for t in testes:
        args = json.dumps(t["args"], ensure_ascii=False)
        esp = str(t["esperado"]).replace("\n", "\\n")
        obt = str(t["obtido"]).replace("\n", "\\n")
        L.append(f"| {t['original']}({args[1:-1]}) | {esp} | {obt} | {'OK' if t['ok'] else 'FALHOU'} |")
    L += ["", "## 5. Decisão humana", "",
          "- [ ] Li a explicação e confere com a intenção do código",
          "- [ ] Revisei as sugestões e concordo com as técnicas/padrões",
          "- [ ] Revisei os casos de teste (faltou algum ramo ou valor-limite?)",
          "- [ ] Aceito o código refatorado"]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("arquivo")
    ap.add_argument("--demo", action="store_true", help="usa resposta pré-gravada (sem API)")
    ap.add_argument("--provedor", choices=["gemini", "anthropic"], default="gemini",
                    help="LLM usado quando não é --demo (padrão: gemini)")
    ap.add_argument("--resposta", help="usa um JSON de resposta salvo (ex.: colado de um chat)")
    ap.add_argument("--corrigido", action="store_true",
                    help="com --demo: usa a 2ª tentativa da IA (sem a regressão da 1ª)")
    a = ap.parse_args()
    pasta = Path(__file__).parent
    codigo = Path(a.arquivo).read_text(encoding="utf-8")

    print("[1/4] Calculando métricas do código original (sem IA)...")
    m_ant = calcular_metricas(codigo)
    print(f"      complexidade máx = {m_ant['complexidade_max']}, duplicação = {m_ant['duplicacao_pct']}%, "
          f"funções acima do limite ({LIMITE_COMPLEXIDADE}): {m_ant['acima_do_limite']}")

    print("[2/4] Modo demo/arquivo: lendo resposta salva..." if (a.demo or a.resposta) else f"[2/4] Consultando a IA ({a.provedor})...")
    arq_demo = "demo_resposta_corrigida.json" if a.corrigido else "demo_resposta.json"
    if a.resposta:
        resp = json.loads(Path(a.resposta).read_text(encoding="utf-8"))
    elif a.demo:
        resp = json.loads((pasta / arq_demo).read_text(encoding="utf-8"))
    else:
        resp = consultar_llm(codigo, m_ant, a.provedor)

    print("[3/4] Executando testes de caracterização e recalculando métricas (sem IA)...")
    codigo_ref = resp["codigo_refatorado"]
    (pasta / "codigo_refatorado.py").write_text(codigo_ref, encoding="utf-8")
    m_dep = calcular_metricas(codigo_ref)
    testes = executar_testes(codigo, codigo_ref, resp["casos_de_teste"])

    print("[4/4] Gerando relatório...")
    rel = relatorio(resp, m_ant, m_dep, testes)
    (pasta / "relatorio.md").write_text(rel, encoding="utf-8")
    print("\n" + rel)


if __name__ == "__main__":
    main()
