# main.py

"""
Este é o arquivo principal e ponto de entrada da aplicação.
Sua responsabilidade é orquestrar o fluxo completo da execução.
"""

# --- 1. IMPORTAÇÕES ---

# Módulos da biblioteca padrão do Python
import sys         # Para acessar argumentos da linha de comando (sys.argv).
import random      # Para gerar a seed aleatória quando nenhuma é fornecida.
import traceback   # Para imprimir informações detalhadas em caso de erro.
import time

# Módulos da biblioteca de terceiros (BRKGA).
from brkga_mp_ipr.enums import Sense, BiasFunctionType # Tipos enumerados para configuração do algoritmo.
from brkga_mp_ipr.types import BrkgaParams             # Classe que armazena os parâmetros do BRKGA.
from brkga_mp_ipr.algorithm import BrkgaMpIpr          # A classe principal do algoritmo BRKGA.

# Módulos do nosso próprio projeto.
from ensalamento_core import EnsalamentoDecoder # A classe que sabe decodificar e avaliar uma solução.
from utils import parse_instancia, formatar_saida # Funções para ler o arquivo e formatar o resultado.


# --- 2. FUNÇÕES PRINCIPAIS ---

def configurar_brkga() -> BrkgaParams:
    """
    Centraliza a configuração dos hiperparâmetros do algoritmo BRKGA.
    Alterar valores aqui modifica o comportamento do algoritmo.
    """
    # Cria uma instância para armazenar os parâmetros.
    params = BrkgaParams()
    
    # --- Parâmetros de População ---
    # Quantidade de soluções (cromossomos) em cada geração. Populações maiores
    # exploram mais o espaço de busca, mas tornam o algoritmo mais lento.
    params.population_size = 1000
    
    # Porcentagem das melhores soluções (elite) que sobrevivem diretamente para a
    # próxima geração, sem sofrer modificações.
    params.elite_percentage = 0.15
    
    # Porcentagem de novas soluções totalmente aleatórias inseridas em cada
    # geração para garantir diversidade e evitar que o algoritmo fique "preso".
    params.mutants_percentage = 0.35
    
    # --- Parâmetros de Cruzamento (Mating) ---
    # Número de pais da elite usados para gerar um descendente.
    params.num_elite_parents = 2
    
    # Número total de pais (elite + não-elite) usados no processo de cruzamento.
    params.total_parents = 3
    
    # Define como a herança do pai de maior elite é favorecida no cruzamento.
    # LINEAR é um tipo comum de viés.
    params.bias_type = BiasFunctionType.LINEAR
    
    # --- Parâmetros Adicionais ---
    # Número de populações evoluindo em paralelo (conceito de "ilhas").
    params.num_independent_populations = 1
    
    # Desativa o "Path Relinking", uma técnica de otimização mais avançada.
    params.pr_number_pairs = 0
    params.pr_percentage = 0.0
    
    # Retorna o objeto de parâmetros pronto para ser usado pelo algoritmo.
    return params

def solver_brkga(caminho_arquivo: str, seed: int, num_geracoes: int):
    """
    Função que orquestra todo o processo de resolução do problema.
    """
    # ETAPA 1: Carrega os dados do problema a partir do arquivo de texto.
    # A função `parse_instancia` lê o .txt e o transforma em objetos Python.
    disciplinas, profs, salas, disc_prof_map = parse_instancia(caminho_arquivo)

    # Exibe um feedback inicial para o usuário sobre os dados carregados.
    print(f"Disciplinas carregadas: {len(disciplinas)}")
    print(f"Professores carregados: {len(profs)}")
    print(f"Salas carregadas: {len(salas)}")

    # ETAPA 2: Prepara os componentes do BRKGA.
    # O Decoder é instanciado com os dados do problema para que ele saiba como avaliar as soluções.
    decoder = EnsalamentoDecoder(disciplinas, profs, salas, disc_prof_map)
    # A função de configuração é chamada para obter os hiperparâmetros.
    brkga_params = configurar_brkga()

    # ETAPA 3: Instancia o algoritmo BRKGA com todos os seus componentes.
    brkga = BrkgaMpIpr(
        decoder=decoder,                # O "cérebro" que entende o problema específico.
        sense=Sense.MINIMIZE,           # O objetivo é MINIMIZAR o valor do fitness (nº de conflitos).
        seed=seed,                      # A semente para garantir resultados reprodutíveis.
        chromosome_size=decoder.total_aulas, # O tamanho de cada solução (um gene para cada aula).
        params=brkga_params             # Os hiperparâmetros que definimos na função anterior.
    )
    # Cria a população inicial de soluções aleatórias.
    brkga.initialize()

    # ETAPA 4: Loop de evolução do algoritmo.
    print("\nIniciando evolução do BRKGA...")

    # Inicia o cronômetro
    start_time = time.perf_counter()    
    
    # O algoritmo irá rodar por `num_geracoes` ciclos, melhorando as soluções a cada passo.
    for gen in range(num_geracoes):
        brkga.evolve() # Executa um ciclo de evolução (seleção, cruzamento, mutação).
        # Imprime o progresso a cada 100 gerações (e na primeira) para o usuário acompanhar.
        if gen % 100 == 0 or gen == 0:
            best_fitness = brkga.get_best_fitness()
            print(f"Geração {gen}: Melhor fitness = {best_fitness}")

    # Para o cronômetro
    total_time = time.perf_counter() - start_time

    # ETAPA 5: Obtém o resultado final após todas as gerações.
    best_chrom = brkga.get_best_chromosome() # Pega o melhor cromossomo (solução) encontrado.
    # Roda o decode uma última vez na melhor solução para garantir que o estado interno
    # do decoder (como `last_individuo`) corresponda à melhor solução.
    best_fitness = decoder.decode(best_chrom, rewrite=True)

    # Retorna todos os dados da melhor solução para serem exibidos.
    return decoder.last_individuo, int(best_fitness), disciplinas, profs, salas, disc_prof_map, total_time


def run():
    """
    Ponto de entrada que gerencia a execução a partir da linha de comando.
    """
    # Valida se o usuário forneceu os argumentos mínimos necessários (nome do script, gerações, arquivo).
    if len(sys.argv) < 3:
        print("Uso: python main.py <num-gerações> <arquivo-instancia> [seed]")
        sys.exit(1) # Encerra o programa se os argumentos estiverem incorretos.

    # O bloco `try...except` captura erros que podem ocorrer durante a execução,
    # evitando que o programa "quebre" abruptamente.
    try:
        # Lê os argumentos da linha de comando.
        num_generations = int(sys.argv[1])   # Primeiro argumento: número de gerações.
        caminho_arquivo = sys.argv[2]        # Segundo argumento: caminho para o arquivo.

        # Lida com o terceiro argumento (opcional): a seed.
        if len(sys.argv) >= 4:
            seed = int(sys.argv[3]) # Se a seed foi fornecida pelo usuário, usa ela.
        else:
            # Se não, gera uma seed aleatória e informa o usuário.
            seed = random.randint(1, 1_000_000)
            print(f"Usando seed aleatória: {seed}")

        # Chama a função principal do solver, passando os parâmetros lidos.
        # Esta é a linha que efetivamente inicia todo o processo de otimização.
        individuo, conflitos, disciplinas, professores, salas, disciplina_professor_map, total_time = solver_brkga(
            caminho_arquivo, seed, num_generations
        )
        
        # Após o solver terminar, chama a função utilitária para criar a tabela de horários formatada.
        saida_formatada = formatar_saida(
            individuo, conflitos, disciplinas, professores, salas, disciplina_professor_map
        )
        # Imprime a tabela de horários no terminal.
        print(saida_formatada)

        # <> ALTERAÇÃO: Adiciona a seção para imprimir o tempo total.
        print("\n--- Métricas de Tempo ---")
        print(f"Tempo total para completar {num_generations} gerações: {total_time:.2f} segundos")


        # Imprime o resumo final com o total de conflitos e a solução em formato de lista.
        print(f"\nNúmero de conflitos: {conflitos}")
        print(f"Melhor solução final detalhada: {individuo}")
        
    # Tratamento de erros específicos para uma melhor experiência do usuário.
    except FileNotFoundError:
        print(f"Erro: O arquivo de instância não foi encontrado em '{caminho_arquivo}'")
    except Exception as e:
        print(f"\nOcorreu um erro inesperado: {e}")
        traceback.print_exc() # Imprime detalhes técnicos do erro para facilitar a depuração.

# Este bloco padrão em Python garante que a função `run()` só seja executada
# quando o arquivo `main.py` é rodado diretamente pelo terminal.
if __name__ == "__main__":
    run() # Inicia a execução do programa.