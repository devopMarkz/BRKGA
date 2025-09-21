# utils.py

"""
Este arquivo contém funções utilitárias que dão suporte ao fluxo principal do programa.
Ele lida com a "entrada" e a "saída" dos dados:

1. parse_instancia: Lê um arquivo de texto formatado e o converte para os objetos Python.
2. formatar_saida: Pega a solução final e a traduz para uma tabela de horários legível.
"""

# --- 1. IMPORTAÇÕES ---

from typing import List, Tuple
# Importa as classes de modelo do nosso arquivo core para que possamos criar
# instâncias delas após ler os dados do arquivo.
from ensalamento_core import Disciplina, Professor, Sala


# --- 2. FUNÇÃO DE LEITURA E PARSE DA INSTÂNCIA ---

def parse_instancia(caminho_arquivo: str) -> Tuple[List[Disciplina], List[Professor], List[Sala], List[str]]:
    """
    Lê um arquivo de texto que descreve a instância do problema e o converte
    em listas de objetos. Esta é uma versão robusta que primeiro localiza as seções
    e depois as processa, evitando erros com linhas em branco ou de ordem.
    """
    try:
        # Abre o arquivo, lê o seu conteúdo e o fecha automaticamente.
        with open(caminho_arquivo, "r", encoding='utf-8') as f:
            # `readlines()` lê todas as linhas em uma lista. `strip()` remove espaços
            # desnecessários no início/fim e `if l.strip()` ignora linhas vazias.
            linhas = [l.strip() for l in f.readlines() if l.strip()]
    except FileNotFoundError:
        # Se o arquivo não for encontrado, informa o erro e retorna listas vazias.
        print(f"ERRO CRÍTICO: Arquivo '{caminho_arquivo}' não encontrado.")
        return [], [], [], []

    disciplinas, professores, salas, disciplina_professor_map = [], [], [], []
    
    try:
        # ETAPA 1: LOCALIZAR ONDE CADA SEÇÃO COMEÇA
        # Procura a primeira linha que começa com o cabeçalho de cada seção e guarda seu índice.
        # Isso torna o parser independente da ordem das seções no arquivo.
        idx_disciplinas = linhas.index([l for l in linhas if l.startswith("disciplinas:")][0])
        idx_professores = linhas.index([l for l in linhas if l.startswith("professores:")][0])
        idx_salas = linhas.index([l for l in linhas if l.startswith("salas:")][0])

        # ETAPA 2: PROCESSAR A SEÇÃO DE DISCIPLINAS
        header_disciplinas = linhas[idx_disciplinas]
        qtd_disciplinas = int(header_disciplinas.split(':')[1]) # Pega a contagem do cabeçalho
        # Itera pelas N linhas seguintes ao cabeçalho.
        for i in range(1, qtd_disciplinas + 1):
            linha = linhas[idx_disciplinas + i]
            partes = linha.split(';')
            if len(partes) >= 7:
                curso, periodo, nome, alunos, precisa_pc, aulas, prof = partes
                # Cria um objeto Disciplina e o adiciona à lista.
                disciplinas.append(Disciplina(
                    curso=curso.strip(), periodo=int(periodo), nome=nome.strip(),
                    numero_alunos=int(alunos), necessita_pc=precisa_pc.lower()=="true",
                    aulas_semana=int(aulas)
                ))
                # Guarda o nome do professor associado a esta disciplina.
                disciplina_professor_map.append(prof.strip())

        # ETAPA 3: PROCESSAR A SEÇÃO DE PROFESSORES
        header_professores = linhas[idx_professores]
        qtd_professores = int(header_professores.split(':')[1]) # Pega a contagem
        for i in range(1, qtd_professores + 1):
            linha = linhas[idx_professores + i]
            partes = linha.split(';')
            nome, disponibilidades = partes[0].strip(), partes[1:]
            # Verifica se o professor já foi adicionado (caso sua disponibilidade esteja em múltiplas linhas).
            prof_existente = next((p for p in professores if p.nome == nome), None)
            # Processa as strings de disponibilidade (ex: "0:1,2") em um dicionário.
            horarios = {int(d.split(":")[0]): set(map(int, d.split(":")[1].split(','))) for d in disponibilidades if ":" in d}
            if prof_existente:
                # Se o professor já existe, apenas atualiza seus horários.
                for dia, hs in horarios.items(): prof_existente.horarios_disponiveis.setdefault(dia, set()).update(hs)
            else:
                # Se é um novo professor, cria o objeto e o adiciona à lista.
                professores.append(Professor(nome=nome, horarios_disponiveis=horarios))
        
        # ETAPA 4: PROCESSAR A SEÇÃO DE SALAS
        header_salas = linhas[idx_salas]
        qtd_salas = int(header_salas.split(':')[1]) # Pega a contagem
        for i in range(1, qtd_salas + 1):
            linha = linhas[idx_salas + i]
            nome, cap, pc = linha.split(";")
            # Cria um objeto Sala e o adiciona à lista.
            salas.append(Sala(nome=nome.strip(), capacidade=int(cap), possui_pc=pc.lower()=="true"))

    except (ValueError, IndexError) as e:
        # Se ocorrer qualquer erro de formato (ex: cabeçalho faltando, letra no lugar de número),
        # o programa avisará de forma clara.
        print("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
        print(f"ERRO CRÍTICO AO LER O ARQUIVO: {e}")
        print("Verifique se os cabeçalhos (disciplinas:, professores:, salas:) existem e se as contagens estão corretas.")
        print("!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!")
        return [], [], [], []

    # Se tudo correu bem, retorna as listas preenchidas.
    return disciplinas, professores, salas, disciplina_professor_map


# --- 3. FUNÇÃO DE FORMATAÇÃO DA SAÍDA ---

def formatar_saida(individuo: List[int], conflitos: int, disciplinas: List[Disciplina],
                   professores: List[Professor], salas: List[Sala],
                   disciplina_professor_map: List[str], num_dias: int = 5, num_horarios: int = 4) -> str:
    """
    Converte a melhor solução encontrada (uma lista de inteiros) em uma
    tabela de horários formatada e legível.
    """
    # Lista com nomes dos dias para exibição.
    dias = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta"]
    aulas_alocadas, aula_idx, prof_map = [], 0, {p.nome: p for p in professores}

    # ETAPA 1: DECODIFICAR A SOLUÇÃO EM DADOS LEGÍVEIS
    # Este loop traduz a lista de números (ex: [15, 7, 23, ...]) em informações de alocação.
    for d_idx, disc in enumerate(disciplinas):
        prof = prof_map.get(disciplina_professor_map[d_idx])
        for _ in range(disc.aulas_semana):
            # Caso especial para disciplinas sem professor definido.
            if not prof:
                aulas_alocadas.append({
                    'curso': disc.curso, 'periodo': f"{disc.periodo}ºP",
                    'disciplina': disc.nome, 'status': "SEM PROFESSOR"
                })
                continue
            
            # Se a solução for menor que o esperado (raro), interrompe.
            if aula_idx >= len(individuo): break

            # Pega o código da aula e avança o índice.
            codigo = individuo[aula_idx]; aula_idx += 1
            # Converte o código numérico em sala, dia e horário.
            sala_idx = codigo // (num_dias * num_horarios)
            dia_idx = (codigo % (num_dias * num_horarios)) // num_horarios
            hor_idx = codigo % num_horarios

            # Adiciona um dicionário com as informações da aula alocada.
            aulas_alocadas.append({
                "curso": disc.curso,
                "periodo": f"{disc.periodo}ºP",
                "disciplina": disc.nome,
                "professor": prof.nome,
                "sala": salas[sala_idx].nome if sala_idx < len(salas) else "Inválida",
                "dia": dias[dia_idx] if 0 <= dia_idx < len(dias) else f"Dia {dia_idx}",
                "horario": f"Horário {hor_idx + 1}"
            })

    # ETAPA 2: ORDENAR AS AULAS PARA MELHOR VISUALIZAÇÃO
    # Ordena a lista de aulas por curso, período, dia e horário, criando uma grade lógica.
    ordem_dias = {nome: idx for idx, nome in enumerate(dias)}
    aulas_alocadas.sort(key=lambda x: (x.get('curso', ''), x.get('periodo', ''), ordem_dias.get(x.get('dia'), 99), x.get('horario', '')))

    # ETAPA 3: MONTAR A STRING DE SAÍDA FINAL
    # Cria o cabeçalho da tabela.
    resultado = ["═"*150, "MELHOR SOLUÇÃO ENCONTRADA - ALOCAÇÃO DE AULAS", "═"*150]
    resultado.append(f"{'CURSO':<25} | {'PERÍODO':<8} | {'DIA':<8} | {'HORÁRIO':<10} | {'DISCIPLINA':<35} | {'PROFESSOR':<20} | {'SALA'}")
    resultado.append("─"*150)

    # Adiciona cada aula formatada como uma linha da tabela.
    for aula in aulas_alocadas:
        if 'status' in aula:
            # Formatação especial para aulas com erro (ex: SEM PROFESSOR).
            curso_info = f"{aula.get('curso', 'N/A'):<25}"
            periodo_info = f"{aula.get('periodo', 'N/A'):<8}"
            resultado.append(f"{curso_info} | {periodo_info} | {'---':<8} | {'---':<10} | {aula['disciplina']:<35} | {aula['status']:<20} | {'---'}")
        else:
            # Formatação padrão para aulas alocadas corretamente.
            # As notações :<25, :<8, etc., garantem o alinhamento das colunas.
            resultado.append(
                f"{aula['curso']:<25} | {aula['periodo']:<8} | {aula['dia']:<8} | {aula['horario']:<10} | "
                f"{aula['disciplina']:<35} | {aula['professor']:<20} | {aula['sala']}"
            )

    # Adiciona o rodapé da tabela com o total de conflitos.
    resultado.extend(["═"*150, f"TOTAL DE CONFLITOS: {conflitos}", "═"*150])
    
    # Junta todas as linhas em uma única string, separadas por quebra de linha, para ser impressa.
    return "\n".join(resultado)