# main.py

"""
Este é o arquivo principal e ponto de entrada da aplicação.
Sua responsabilidade é orquestrar o fluxo completo da execução.
"""

# --- 1. IMPORTAÇÕES ---

# Módulos da biblioteca padrão do Python
import sys
import random
import traceback
import time

# Módulos da biblioteca de terceiros (BRKGA).
from brkga_mp_ipr.enums import Sense, BiasFunctionType # Tipos enumerados para configuração do algoritmo.
from brkga_mp_ipr.types import BrkgaParams             # Classe que armazena os parâmetros do BRKGA.
from brkga_mp_ipr.algorithm import BrkgaMpIpr          # A classe principal do algoritmo BRKGA.

# Módulos do nosso próprio projeto.
from ensalamento_core import EnsalamentoDecoder # A classe que sabe decodificar e avaliar uma solução.
from utils import parse_instancia, formatar_saida # Funções para ler o arquivo e formatar o resultado.
# <> NOVO: Importa as funções de conexão com o banco de dados e a biblioteca psycopg2.
from db_connection import get_conn, close_connection
import psycopg2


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
    (Esta versão foi simplificada para não imprimir os detalhes, apenas retornar os resultados)
    """
    # ETAPA 1: Carrega os dados do problema a partir do arquivo de texto.
    # A função `parse_instancia` lê o .txt e o transforma em objetos Python.
    disciplinas, profs, salas, disc_prof_map = parse_instancia(caminho_arquivo)

    # ETAPA 2: Prepara os componentes do BRKGA.
    # O Decoder é instanciado com os dados do problema para que ele saiba como avaliar as soluções.
    decoder = EnsalamentoDecoder(disciplinas, profs, salas, disc_prof_map)
    # A função de configuração é chamada para obter os hiperparâmetros.
    brkga_params = configurar_brkga()

    # ETAPA 3: Instancia o algoritmo BRKGA com todos os seus componentes.
    brkga = BrkgaMpIpr(
        decoder=decoder,
        sense=Sense.MINIMIZE,
        seed=seed,
        chromosome_size=decoder.total_aulas,
        params=brkga_params
    )
    # Cria a população inicial de soluções aleatórias.
    brkga.initialize()

    # ETAPA 4: Loop de evolução do algoritmo.
    start_time = time.perf_counter()
    
    # O algoritmo irá rodar por `num_geracoes` ciclos, melhorando as soluções a cada passo.
    # Removemos o print de progresso para um log mais limpo durante o loop de 30 execuções.
    for _ in range(num_geracoes):
        brkga.evolve()

    total_time = time.perf_counter() - start_time

    # ETAPA 5: Obtém o resultado final após todas as gerações.
    best_chrom = brkga.get_best_chromosome() # Pega o melhor cromossomo (solução) encontrado.
    # Roda o decode uma última vez na melhor solução para garantir que o estado interno
    # do decoder (como `last_individuo`) corresponda à melhor solução.
    best_fitness = decoder.decode(best_chrom, rewrite=True)
    
    # <> NOVO: Captura o número de execuções do decoder.
    num_decoder_execs = decoder.decode_count

    # Retorna os resultados brutos, incluindo o novo contador.
    return decoder.last_individuo, int(best_fitness), total_time, num_decoder_execs


def run_experiments(num_execucoes: int, nome_cenario: str, caminho_arquivo: str, num_geracoes: int):
    """
    Função principal que executa o loop de testes e salva no banco de dados.
    """
    print(f"--- Iniciando bateria de {num_execucoes} testes para: {nome_cenario} ---")
    
    for i in range(num_execucoes):
        try:
            # Gera uma seed aleatória para cada execução para garantir variedade
            seed = random.randint(1, 1_000_000)
            
            # 1. RODA O ALGORITMO e obtém os resultados
            # <> ALTERAÇÃO: Captura a nova variável 'decoder_execs'.
            individuo, conflitos, tempo_total, decoder_execs = solver_brkga(
                caminho_arquivo, seed, num_geracoes
            )
            
            print(f"Execução {i + 1}/{num_execucoes}: Fitness = {conflitos}, Tempo = {tempo_total:.2f}s, Decoder Execs = {decoder_execs}, Seed = {seed}")

            # 2. CONECTA AO BANCO DE DADOS
            conn = get_conn()
            cursor = conn.cursor()

            # 3. ENCONTRA A LINHA CORRETA PARA ATUALIZAR
            # Busca o id_teste da primeira linha do cenário correto onde os dados do Python ainda estão nulos
            sql_select = """
                SELECT id_teste FROM testes_algoritmos_1
                WHERE nome_instancia = %s AND fitness_brkga_py IS NULL
                ORDER BY id_teste
                LIMIT 1
            """
            cursor.execute(sql_select, (nome_cenario,))
            resultado = cursor.fetchone()

            if resultado:
                id_para_atualizar = resultado[0]

                # 4. ATUALIZA A LINHA ENCONTRADA COM OS RESULTADOS DO PYTHON
                # <> ALTERAÇÃO: Adiciona a coluna 'num_exec_decoder' ao UPDATE.
                sql_update = """
                    UPDATE testes_algoritmos_1
                    SET fitness_brkga_py = %s, tempo_brkga_py = %s, melhor_individuo_py = %s, num_exec_decoder = %s
                    WHERE id_teste = %s
                """
                # Converte a lista de inteiros do indivíduo para uma string
                individuo_str = str(individuo)
                
                # <> ALTERAÇÃO: Passa 'decoder_execs' como parâmetro para a query.
                cursor.execute(sql_update, (conflitos, tempo_total, individuo_str, decoder_execs, id_para_atualizar))
                conn.commit() # Salva (comita) a transação
                print(f" -> Sucesso: Dados salvos no id_teste = {id_para_atualizar}")
            else:
                print(f" -> AVISO: Nenhuma linha vazia encontrada para o '{nome_cenario}'. Verifique se o código Java já inseriu os 30 registros.")

            cursor.close()

        except Exception as e:
            print(f"ERRO na execução {i + 1}: {e}")
            traceback.print_exc()

    print(f"\n--- Bateria de testes para {nome_cenario} finalizada. ---")


# Este bloco padrão em Python garante que o código abaixo só seja executado
# quando o arquivo `main.py` é rodado diretamente pelo terminal.
if __name__ == "__main__":
    # --------------------------------------------------------------------------
    # --- ÁREA DE CONFIGURAÇÃO DOS EXPERIMENTOS ---
    # --------------------------------------------------------------------------
    # Altere os valores aqui para cada bateria de testes.

    NUMERO_DE_EXECUCOES = 30
    NUMERO_DE_GERACOES = 500 # Use o mesmo número do seu código Java para uma comparação justa

    # Descomente o cenário que você quer testar:

    # --- CENÁRIO 1 ---
    NOME_DO_CENARIO_DB = "Cenário 1" # O nome EXATO que você usou no INSERT do Java
    CAMINHO_DO_ARQUIVO_TXT = "arquivos_para_teste/Cenario_1.txt"
    
    # --- CENÁRIO 2 ---
    # NOME_DO_CENARIO_DB = "Cenário 2"
    # CAMINHO_DO_ARQUIVO_TXT = "arquivos_para_teste/Cenario_2.txt"
    
    # etc...

    # --------------------------------------------------------------------------

    try:
        # Ponto de entrada que inicia o processo
        # PARA RODAR O CÓDIGO, DIGITE NO TERMINAL:
        # 1 - .\.venv\Scripts\Activate.ps1
        # 2 - python main.py
        run_experiments(NUMERO_DE_EXECUCOES, NOME_DO_CENARIO_DB, CAMINHO_DO_ARQUIVO_TXT, NUMERO_DE_GERACOES)

    finally:
        # Garante que a conexão com o banco seja fechada no final, mesmo se ocorrer um erro.
        close_connection()