# validador_instancia.py
import sys

def validar_arquivo(caminho_arquivo):
    print(f"--- Validando o arquivo: {caminho_arquivo} ---")
    try:
        with open(caminho_arquivo, "r", encoding='utf-8') as f:
            linhas = [l.strip() for l in f.readlines() if l.strip()]
    except FileNotFoundError:
        print(f"ERRO FATAL: Arquivo '{caminho_arquivo}' não encontrado.")
        return False

    erros = []
    secoes = {"disciplinas": [], "professores": [], "salas": []}
    secao_atual = None

    # Separa as linhas em seções
    for linha in linhas:
        if linha.startswith("disciplinas:"):
            secao_atual = "disciplinas"
            secoes[secao_atual].append(linha)
        elif linha.startswith("professores:"):
            secao_atual = "professores"
            secoes[secao_atual].append(linha)
        elif linha.startswith("salas:"):
            secao_atual = "salas"
            secoes[secao_atual].append(linha)
        elif secao_atual:
            secoes[secao_atual].append(linha)

    # 1. Validação dos Cabeçalhos e Contagens
    for nome, conteudo in secoes.items():
        if not conteudo:
            erros.append(f"ERRO: Seção '{nome}:' não encontrada ou vazia.")
            continue
        
        header = conteudo[0]
        try:
            count_declarado = int(header.split(':')[1])
            count_real = len(conteudo) - 1
            if count_declarado != count_real:
                erros.append(
                    f"ERRO na seção '{nome}': Declarado '{count_declarado}', mas encontrado '{count_real}' linhas."
                )
            else:
                print(f"OK: Contagem da seção '{nome}' está correta ({count_real} itens).")
        except (ValueError, IndexError):
            erros.append(f"ERRO: Cabeçalho da seção '{nome}' está mal formatado: '{header}'")

    if erros:
        for erro in erros:
            print(erro)
        return False

    # 2. Validação de Consistência dos Professores
    try:
        professores_disciplinas = set()
        for linha in secoes["disciplinas"][1:]:
            partes = linha.split(';')
            if len(partes) >= 7:
                professores_disciplinas.add(partes[6].strip())
            else:
                erros.append(f"ERRO de formato na linha de disciplina: {linha}")

        professores_definidos = set()
        for linha in secoes["professores"][1:]:
            partes = linha.split(';')
            if len(partes) >= 1:
                professores_definidos.add(partes[0].strip())
            else:
                 erros.append(f"ERRO de formato na linha de professor: {linha}")

        professores_faltando = professores_disciplinas - professores_definidos
        if professores_faltando:
            erros.append(
                f"ERRO de consistência: Os seguintes professores são usados nas disciplinas, mas não definidos na seção 'professores':"
            )
            for prof in sorted(list(professores_faltando)):
                erros.append(f" - {prof}")
        else:
            print("OK: Todos os professores das disciplinas estão definidos corretamente.")

    except Exception as e:
        erros.append(f"ERRO inesperado durante a validação de consistência: {e}")


    if erros:
        print("\n--- RESUMO DOS ERROS ENCONTRADOS ---")
        for erro in erros:
            print(erro)
        return False
    
    print("\n-----------------------------------------")
    print("✅ Arquivo de instância parece estar VÁLIDO!")
    print("-----------------------------------------")
    return True

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python validador_instancia.py <caminho_para_o_arquivo.txt>")
    else:
        validar_arquivo(sys.argv[1])