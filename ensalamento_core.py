# ensalamento_core.py

"""
Este arquivo define o "coração" do problema de ensalamento.
Ele contém:
1. Os Modelos de Dados (dataclasses): Estruturas que representam as entidades
   do mundo real, como Disciplinas, Professores e Salas.
2. O Decoder do BRKGA: A classe `EnsalamentoDecoder`, que é a peça mais
   importante para o algoritmo, pois ela traduz uma solução genérica do BRKGA
   (um vetor de números) em uma solução específica para o nosso problema (um
   horário de aulas) e avalia sua qualidade (calculando os conflitos).
"""

# --- 1. IMPORTAÇÕES ---

from dataclasses import dataclass
from typing import Dict, Set, List, Tuple


# --- 2. MODELOS DE DADOS (DATA CLASSES) ---
# Usamos @dataclass para criar classes de forma concisa, ideal para
# armazenar dados de forma estruturada.

@dataclass
class Disciplina:
    """Representa uma disciplina com todos os seus requisitos e a qual turma pertence."""
    curso: str             # Nome do curso ao qual a disciplina pertence (ex: "Direito").
    periodo: int           # Período/semestre da disciplina (ex: 1, 3, 5).
    nome: str              # Nome da disciplina, ex: "Cálculo I".
    numero_alunos: int     # Quantidade de alunos matriculados na disciplina.
    necessita_pc: bool     # True se a disciplina precisa de uma sala com computadores.
    aulas_semana: int      # Número de aulas (slots de horário) que a disciplina ocupa por semana.

@dataclass
class Professor:
    """Representa um professor e sua respectiva disponibilidade de horários."""
    nome: str                  # Nome do professor, usado como identificador único.
    horarios_disponiveis: Dict[int, Set[int]]  # Dicionário onde a chave é o dia da semana (0=Seg, 1=Ter,...)
                                               # e o valor é um conjunto de horários disponíveis nesse dia (0, 1, 2...).

@dataclass
class Sala:
    """Representa uma sala de aula física com suas características."""
    nome: str          # Nome/número da sala, ex: "Sala 101" ou "Laboratório B".
    capacidade: int    # Número máximo de alunos que a sala comporta.
    possui_pc: bool    # True se a sala é um laboratório com computadores.


# --- 3. DECODER DO BRKGA ---

class EnsalamentoDecoder:
    """
    A classe Decoder é a ponte entre o algoritmo BRKGA e o problema específico.
    Sua principal função é pegar um "cromossomo" (um vetor de números aleatórios)
    e decodificá-lo em uma solução candidata para o ensalamento, calculando
    uma pontuação (fitness) para ela, que no nosso caso é o número de conflitos.
    """

    def __init__(self, disciplinas: List[Disciplina], professores: List[Professor], salas: List[Sala],
                 disciplina_professor_map: List[str], num_horarios: int = 4, num_dias: int = 5):
        """
        Construtor do Decoder. Ele é inicializado com todos os dados da instância
        do problema (disciplinas, professores, etc.) para ter o contexto necessário
        para avaliar qualquer solução.
        """
        # --- Armazenamento dos Dados da Instância ---
        self.disciplinas = disciplinas
        self.professores = professores
        self.salas = salas
        self.disciplina_professor_map = disciplina_professor_map  # Mapeia qual professor leciona cada disciplina.

        # --- Parâmetros Gerais do Horário ---
        self.num_horarios = num_horarios  # Ex: 4 horários por dia.
        self.num_dias = num_dias          # Ex: 5 dias na semana.

        # --- Valores Calculados para Otimização ---
        # O tamanho do cromossomo no BRKGA será igual ao número total de aulas a serem alocadas.
        self.total_aulas = sum(d.aulas_semana for d in disciplinas)

        # O número total de combinações possíveis (slots) de sala, dia e horário.
        # Este valor é crucial para mapear os genes do cromossomo para alocações específicas.
        self.total_comb = len(salas) * num_dias * num_horarios if salas else 0

        # Armazena a última solução decodificada na forma de inteiros, útil para análise posterior.
        self.last_individuo: List[int] = []

        # <> NOVO: Inicializa o contador de execuções do decoder.
        self.decode_count = 0

    def decode(self, chromosome: List[float], rewrite: bool) -> float:
        """
        Este é o método principal do decoder. Ele recebe um cromossomo e calcula seu fitness.

        :param chromosome: Uma lista de números de ponto flutuante (entre 0.0 e 1.0) gerada pelo BRKGA.
                           O tamanho da lista é igual a `self.total_aulas`.
        :param rewrite: Um booleano que indica se devemos guardar a solução decodificada em `self.last_individuo`.
        :return: Um valor float que representa o custo (fitness) da solução, ou seja, o número total de conflitos.
        """
        # <> NOVO: Incrementa o contador toda vez que a função é chamada.
        self.decode_count += 1

        # Caso de borda: se não houver salas, todas as aulas são automaticamente um conflito.
        if self.total_comb == 0:
            return float(self.total_aulas)

        # ETAPA 1: TRADUÇÃO DO CROMOSSOMO
        # Cada "gene" (número float) do cromossomo é mapeado para um "código" inteiro.
        # Esse código representa uma combinação única de (sala, dia, horário).
        individuo = [int(min(max(k, 0.0), 0.999999999) * self.total_comb) for k in chromosome]

        # ETAPA 2: INICIALIZAÇÃO DOS CONTROLES DE CONFLITO
        conflitos = 0  # Contador de violações de regras.
        
        # Dicionários para rastrear a ocupação de recursos em cada horário (slot).
        # Usamos sets para uma verificação de existência (ex: `slot in ...`) muito rápida.
        prof_ocupados: Dict[str, Set[int]] = {}  # Rastreia slots já ocupados por cada professor.
        sala_ocupados: Dict[int, Set[int]] = {}  # Rastreia slots já ocupados por cada sala.
        turma_ocupada: Dict[Tuple[str, int], Set[int]] = {} # Rastreia slots ocupados por cada turma (curso/período).
        
        # Mapeamento de nome para objeto Professor para buscas rápidas dentro do loop.
        prof_map = {p.nome: p for p in self.professores}

        # ETAPA 3: AVALIAÇÃO DA SOLUÇÃO
        aula_idx = 0
        # Itera sobre cada disciplina para alocar todas as suas aulas semanais.
        for d_idx, disc in enumerate(self.disciplinas):
            prof_nome = self.disciplina_professor_map[d_idx]
            prof = prof_map.get(prof_nome)

            # Se a disciplina não tem um professor associado, todas as suas aulas são conflitos.
            if not prof:
                conflitos += disc.aulas_semana
                aula_idx += disc.aulas_semana
                continue

            # Para cada aula que a disciplina exige na semana...
            for _ in range(disc.aulas_semana):
                # Se o cromossomo for menor que o esperado (caso raro), conta como conflito.
                if aula_idx >= len(individuo):
                    conflitos += 1; aula_idx += 1; continue

                # Pega o código inteiro correspondente a esta aula.
                codigo = individuo[aula_idx]

                # Decodifica o 'código' para obter os índices da sala, dia e horário.
                # Esta é a "mágica" da representação: um único número é traduzido em 3 coordenadas.
                sala_idx = codigo // (self.num_dias * self.num_horarios)
                resto = codigo % (self.num_dias * self.num_horarios)
                dia_idx = resto // self.num_horarios
                hor_idx = resto % self.num_horarios

                # Se o índice da sala for inválido (maior que o número de salas), é um conflito.
                if sala_idx >= len(self.salas):
                    conflitos += 1; aula_idx += 1; continue

                # Cria um identificador único para o slot de tempo (dia + horário).
                slot = dia_idx * self.num_horarios + hor_idx
                sala = self.salas[sala_idx]
                chave_turma = (disc.curso, disc.periodo)
                
                # --- VERIFICAÇÃO DAS REGRAS DE NEGÓCIO (CONFLITOS) ---
                # Cada `if` aqui representa uma regra que, se violada, incrementa o contador de conflitos.

                # REGRA 1: A turma (curso/período) não pode ter duas aulas diferentes no mesmo horário.
                if slot in turma_ocupada.setdefault(chave_turma, set()): conflitos += 1
                
                # REGRA 2: Professor deve estar disponível no dia/horário especificado.
                if dia_idx not in prof.horarios_disponiveis or hor_idx not in prof.horarios_disponiveis.get(dia_idx, set()): conflitos += 1
                
                # REGRA 3: Professor não pode dar duas aulas no mesmo horário.
                if slot in prof_ocupados.setdefault(prof.nome, set()): conflitos += 1
                
                # REGRA 4: Sala não pode ser usada por duas turmas no mesmo horário.
                if slot in sala_ocupados.setdefault(sala_idx, set()): conflitos += 1
                
                # REGRA 5: Capacidade da sala deve ser suficiente para o número de alunos.
                if sala.capacidade < disc.numero_alunos: conflitos += 1
                
                # REGRA 6: Se a disciplina precisa de PC, a sala deve ter PCs.
                if disc.necessita_pc and not sala.possui_pc: conflitos += 1

                # --- ATUALIZAÇÃO DO ESTADO ---
                # Independentemente de ter havido conflito, marcamos os recursos como ocupados
                # para detectar colisões múltiplas no mesmo slot dentro desta mesma solução.
                turma_ocupada[chave_turma].add(slot)
                prof_ocupados[prof.nome].add(slot)
                sala_ocupados[sala_idx].add(slot)
                
                # Avança para a próxima aula a ser alocada.
                aula_idx += 1

        # Se solicitado pelo algoritmo, armazena esta solução decodificada (já como inteiros).
        if rewrite:
            self.last_individuo = individuo

        # O fitness é o número total de conflitos. O BRKGA tentará minimizar este valor.
        return float(conflitos)