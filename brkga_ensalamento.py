import sys
import random
from dataclasses import dataclass
from typing import Dict, Set, List, Tuple
from brkga_mp_ipr.enums import Sense, BiasFunctionType, PathRelinkingType, PathRelinkingSelection
from brkga_mp_ipr.types import BrkgaParams
from brkga_mp_ipr.algorithm import BrkgaMpIpr

@dataclass
class Disciplina:
    nome: str
    numero_alunos: int
    necessita_pc: bool
    aulas_semana: int

@dataclass
class Professor:
    nome: str
    horarios_disponiveis: Dict[int, Set[int]]

@dataclass
class Sala:
    nome: str
    capacidade: int
    possui_pc: bool

def parse_instancia(caminho_arquivo: str) -> Tuple[List[Disciplina], List[Professor], List[Sala], List[str]]:
    with open(caminho_arquivo, "r", encoding='utf-8') as f:
        texto = f.read()

    linhas = [l.strip() for l in texto.splitlines() if l.strip()]
    i = 0
    disciplinas: List[Disciplina] = []
    professores: List[Professor] = []
    salas: List[Sala] = []
    disciplina_professor_map: List[str] = []  # ⭐ NOVO: Mapeamento disciplina → professor

    while i < len(linhas):
        linha = linhas[i]
        if linha.startswith("disciplinas:"):
            qtd = int(linha.split(":")[1])
            i += 1
            for _ in range(qtd):
                partes = linhas[i].split(";")
                if len(partes) >= 5:  # ⭐ AGORA COM 5 PARTES
                    nome, alunos, precisa, aulas, professor = partes[0], partes[1], partes[2], partes[3], partes[4]
                    disciplinas.append(
                        Disciplina(
                            nome=nome,
                            numero_alunos=int(alunos),
                            necessita_pc=precisa.lower() == "true",
                            aulas_semana=int(aulas),
                        )
                    )
                    disciplina_professor_map.append(professor)  # ⭐ ADICIONA AO MAPEAMENTO
                i += 1
            continue

        if linha.startswith("professores:"):
            qtd = int(linha.split(":")[1])
            i += 1
            for _ in range(qtd):
                partes = linhas[i].split(";")
                nome = partes[0]
                disponibilidades = partes[1:]
                
                # Verifica se professor já existe
                professor_existente = None
                for prof in professores:
                    if prof.nome == nome:
                        professor_existente = prof
                        break
                
                # Processa cada disponibilidade
                horarios_disponiveis = {}
                for disp in disponibilidades:
                    if ":" in disp:
                        dia_str, horarios_str = disp.split(":")
                        try:
                            dia = int(dia_str)
                            horarios = set(int(h) for h in horarios_str.split(",") if h.strip() != "")
                            if horarios:
                                horarios_disponiveis[dia] = horarios
                        except ValueError:
                            continue
                
                if professor_existente:
                    # Atualiza professor existente com novos horários
                    for dia, horarios in horarios_disponiveis.items():
                        if dia in professor_existente.horarios_disponiveis:
                            professor_existente.horarios_disponiveis[dia].update(horarios)
                        else:
                            professor_existente.horarios_disponiveis[dia] = horarios
                else:
                    # Cria novo professor
                    professores.append(Professor(nome=nome, horarios_disponiveis=horarios_disponiveis))
                
                i += 1
            continue

        if linha.startswith("salas:"):
            qtd = int(linha.split(":")[1])
            i += 1
            for _ in range(qtd):
                nome, cap, pc = linhas[i].split(";")
                salas.append(Sala(nome=nome, capacidade=int(cap), possui_pc=pc.lower() == "true"))
                i += 1
            continue

        i += 1

    return disciplinas, professores, salas, disciplina_professor_map  # ⭐ RETORNA O MAPEAMENTO

class EnsalamentoDecoder:
    def __init__(self, disciplinas, professores, salas, disciplina_professor_map, num_horarios=4, num_dias=5):
        self.disciplinas = disciplinas
        self.professores = professores
        self.salas = salas
        self.disciplina_professor_map = disciplina_professor_map  # ⭐ NOVO MAPEAMENTO
        self.num_horarios = num_horarios
        self.num_dias = num_dias
        self.total_aulas = sum(d.aulas_semana for d in disciplinas)
        self.total_comb = len(salas) * num_dias * num_horarios
        self.last_individuo: List[int] = []

    def decode(self, chromosome, rewrite: bool) -> float:
        individuo: List[int] = []
        for k in chromosome:
            v = int(min(max(k, 0.0), 0.999999999) * self.total_comb)
            individuo.append(v)

        conflitos = 0
        prof_ocupados: Dict[str, Set[int]] = {}
        sala_ocupados: Dict[int, Set[int]] = {}

        aula_idx = 0
        for d_idx, disc in enumerate(self.disciplinas):
            # ⭐ ENCONTRA O PROFESSOR CORRETO PARA ESTA DISCIPLINA:
            prof = None
            for p in self.professores:
                if p.nome == self.disciplina_professor_map[d_idx]:
                    prof = p
                    break
            
            if prof is None:
                conflitos += disc.aulas_semana
                aula_idx += disc.aulas_semana
                continue
                
            for _ in range(disc.aulas_semana):
                if aula_idx >= len(individuo):
                    conflitos += 1
                    aula_idx += 1
                    continue
                    
                codigo = individuo[aula_idx]
                sala_idx = codigo // (self.num_dias * self.num_horarios)
                resto = codigo % (self.num_dias * self.num_horarios)
                dia_idx = resto // self.num_horarios
                hor_idx = resto % self.num_horarios
                
                if sala_idx >= len(self.salas):
                    conflitos += 1
                    aula_idx += 1
                    continue
                
                # Verifica disponibilidade do professor
                if dia_idx not in prof.horarios_disponiveis or hor_idx not in prof.horarios_disponiveis[dia_idx]:
                    conflitos += 1

                # Verifica conflito de horário do professor
                prof_ocupados.setdefault(prof.nome, set())
                slot = dia_idx * self.num_horarios + hor_idx
                if slot in prof_ocupados[prof.nome]:
                    conflitos += 1
                else:
                    prof_ocupados[prof.nome].add(slot)

                # Verifica conflito de horário da sala
                sala_ocupados.setdefault(sala_idx, set())
                if slot in sala_ocupados[sala_idx]:
                    conflitos += 1
                else:
                    sala_ocupados[sala_idx].add(slot)

                # Verifica capacidade da sala
                sala = self.salas[sala_idx]
                if sala.capacidade < disc.numero_alunos:
                    conflitos += 1
                
                # Verifica necessidade de PC
                if disc.necessita_pc and not sala.possui_pc:
                    conflitos += 1

                aula_idx += 1

        self.last_individuo = individuo
        return float(conflitos)

def configurar_brkga():
    brkga_params = BrkgaParams()
    brkga_params.population_size = 200
    brkga_params.elite_percentage = 0.15
    brkga_params.mutants_percentage = 0.10
    brkga_params.num_elite_parents = 2
    brkga_params.total_parents = 3
    brkga_params.bias_type = BiasFunctionType.LINEAR
    brkga_params.num_independent_populations = 1
    brkga_params.pr_number_pairs = 0
    brkga_params.pr_minimum_distance = 0.0
    brkga_params.pr_type = PathRelinkingType.DIRECT
    brkga_params.pr_selection = PathRelinkingSelection.BESTSOLUTION
    brkga_params.alpha_block_size = 0.0
    brkga_params.pr_percentage = 0.0
    return brkga_params

def formatar_saida(individuo, conflitos, disciplinas, professores, salas, disciplina_professor_map, num_dias=5, num_horarios=4):
    dias_semana = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta"]
    
    aulas_alocadas = []
    aula_idx = 0
    
    for d_idx, disc in enumerate(disciplinas):
        # ⭐ ENCONTRA O PROFESSOR CORRETO:
        prof = None
        for p in professores:
            if p.nome == disciplina_professor_map[d_idx]:
                prof = p
                break
            
        if prof is None:
            for _ in range(disc.aulas_semana):
                aulas_alocadas.append({
                    'disciplina': disc.nome,
                    'professor': "N/A",
                    'sala': "N/A",
                    'dia': "N/A",
                    'horario': "N/A",
                    'status': "SEM PROFESSOR"
                })
                aula_idx += 1
            continue
            
        for aula_num in range(disc.aulas_semana):
            if aula_idx >= len(individuo):
                break
                
            codigo = individuo[aula_idx]
            sala_idx = codigo // (num_dias * num_horarios)
            resto = codigo % (num_dias * num_horarios)
            dia_idx = resto // num_horarios
            hor_idx = resto % num_horarios
            
            if sala_idx < len(salas):
                sala_nome = salas[sala_idx].nome
            else:
                sala_nome = "Sala não encontrada"
            
            aulas_alocadas.append({
                "disciplina": disc.nome,
                "professor": prof.nome,
                "sala": sala_nome,
                "dia": dias_semana[dia_idx] if 0 <= dia_idx < len(dias_semana) else f"Dia {dia_idx}",
                "horario": f"Horário {hor_idx + 1}" if hor_idx >= 0 else "Horário N/A"
            })
            aula_idx += 1
    
    # Ordena por dia e horário
    ordem_dias = {nome: idx for idx, nome in enumerate(dias_semana)}
    aulas_alocadas.sort(key=lambda x: (ordem_dias.get(x['dia'], 99), x['horario']))
    
    resultado = []
    resultado.append("═" * 80)
    resultado.append("MELHOR SOLUÇÃO ENCONTRADA - ALOCAÇÃO DE AULAS")
    resultado.append("═" * 80)
    
    for aula in aulas_alocadas:
        if 'status' in aula:
            resultado.append(f"{aula['disciplina']} | {aula['status']}")
        else:
            resultado.append(f"{aula['dia']:>8} | {aula['horario']:>10} | {aula['disciplina']:25} | Prof: {aula['professor']:15} | Sala: {aula['sala']}")
    
    resultado.append("═" * 80)
    resultado.append(f"TOTAL DE CONFLITOS: {conflitos}")
    resultado.append("═" * 80)
    
    return "\n".join(resultado)

def solver_brkga(caminho_arquivo: str, seed=None, num_geracoes=200, num_horarios=4, num_dias=5):
    if seed is None:
        seed = random.randint(1, 1000000)
        print(f"Usando seed aleatória: {seed}")
    
    # ⭐ AGORA RECEBE 4 VALORES
    disciplinas, professores, salas, disciplina_professor_map = parse_instancia(caminho_arquivo)
    
    print(f"Disciplinas carregadas: {len(disciplinas)}")
    print(f"Professores carregados: {len(professores)}")
    print(f"Salas carregadas: {len(salas)}")
    
    # ⭐ PASSA O MAPEAMENTO PARA O DECODER
    decoder = EnsalamentoDecoder(disciplinas, professores, salas, disciplina_professor_map, num_horarios, num_dias)
    brkga_params = configurar_brkga()

    brkga = BrkgaMpIpr(
        decoder=decoder,
        sense=Sense.MINIMIZE,
        seed=seed,
        chromosome_size=decoder.total_aulas,
        params=brkga_params
    )

    brkga.initialize()
    
    for gen in range(num_geracoes):
        brkga.evolve()
        if gen % 100 == 0:
            best_fitness = brkga.get_best_fitness()
            print(f"Geração {gen}: Melhor fitness = {best_fitness}")

    best_fitness = brkga.get_best_fitness()
    best_chrom = brkga.get_best_chromosome()
    _ = decoder.decode(best_chrom, rewrite=False)
    individuo_inteiros = decoder.last_individuo

    return individuo_inteiros, int(best_fitness), disciplinas, professores, salas, disciplina_professor_map

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Uso: python brkga_ensalamento.py <num-gerações> <arquivo-instancia> [seed]")
        sys.exit(1)

    num_generations = int(sys.argv[1])
    caminho_arquivo = sys.argv[2]
    seed = int(sys.argv[3]) if len(sys.argv) >= 4 else None

    try:
        # ⭐ AGORA RECEBE 6 VALORES
        individuo, conflitos, disciplinas, professores, salas, disciplina_professor_map = solver_brkga(
            caminho_arquivo, seed=seed, num_geracoes=num_generations
        )
        
        # ⭐ PASSA O MAPEAMENTO PARA A FORMATAÇÃO
        saida_formatada = formatar_saida(individuo, conflitos, disciplinas, professores, salas, disciplina_professor_map)
        print(saida_formatada)
        
        print(f"\nNúmero de conflitos: {conflitos}")
        print(f"Melhor solução final detalhada: {individuo}")
        
    except Exception as e:
        print(f"Erro durante a execução: {e}")
        import traceback
        traceback.print_exc()