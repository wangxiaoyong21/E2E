# The code in this file utilizes the RD-GEN tool to generate the topology of the task DAG. 
# It then employs the method described in the main-text of paper to generate the task parameters.
import random
from subprocess import run
import pandas as pd
import os
import json
# Data structure of the task DAG
class DAG:
    def __init__(self):
        M = []  # The adjacency matrix of the DAG
        V = []  # Task set of nodes
        cp = [] # Critical path
        ns = 0  # Number of source nodes
        ne = 0  # Number of terminal nodes

# Data structure of the task node
class Task:
    def __init__(self):
        T = 0
        WCET = 0

# Generate the topology and node parameters of a task graph
# n: total number of nodes, ns: number of source nodes, ne: number of terminal nodes, O_degree/I_degree: maximum in-out degree, sumU: total utilization, Rate: critical path factor
def initDAG(n, ns, ne, O_degree, I_degree, sumU, Rate):
    newDAG = DAG()
    newDAG.M = get_RD_GEN_M(n, ns, ne, O_degree, I_degree)
    newDAG.V = getV(n, sumU)
    newDAG.ns = ns
    newDAG.ne = ne
    newDAG.cp = get_cp(newDAG, Rate)
    return newDAG

# Generate the topology of the graph, returned as an adjacency matrix
# n: total number of nodes, ns: number of source nodes, ne: number of terminal nodes, O_degree/I_degree: maximum access degree
def get_RD_GEN_M(n, ns, ne, O_degree, I_degree):
    M = []
    RD_GEN_user(n, ns, ne, O_degree, I_degree)
    M = read_RD_GEN_DAG(n)
    return M


# Generate node parameters for each task, including period and execution time
# n: total number of tasks, sumU: total utilization
def getV(n, sumU):
    V = []
    U = UUnifast(n, sumU)
    for i in range(n):
        task = Task()
        task.T = get_T()
        task.WCET = int(task.T*U[i])
        V.append(task)
    return V

# Select the critical path randomly
def get_cp(DAGx, Rate):
    chains = get_Chains(DAGx)
    critical_path = []
    P_num = int(max(1, Rate*len(chains)))
    random_integers = []
    while len(random_integers) < P_num:
        ri = random.randint(0, len(chains)-1)
        if ri not in random_integers:
            random_integers.append(ri)
    for i in random_integers:
        critical_path.append(chains[i])
    return critical_path

# Use the deep search to return all end-to-end chains in the DAG
def get_Chains(DAGx):
    Queue = []
    Chains = []
    visited = []
    n = len(DAGx.V)
    for i in range(DAGx.ns):
        Queue.append(i)
        while len(Queue):
            temp = Queue[-1]
            if temp >= n-DAGx.ne:
                Chains.append(Queue.copy())
                Queue.pop()
                continue
            all_visited = 1
            for j in range(n):
                if DAGx.M[temp][j] and [Queue.copy(), j] not in visited:
                    visited.append([Queue.copy(), j])
                    Queue.append(j)
                    all_visited = 0
                    break
            if all_visited:
                Queue.pop()
    return Chains

# Use the RD_GEN tool to generate the topology file of the graph and store it in dag_0.yaml
# Write the parameters to the configuration file and then start the system instruction to run RD_GEN
def RD_GEN_user(n, ns, ne, O_degree, I_degree):
    seed = str(random.randint(1, 999))
    I_list = []
    for i in range(I_degree):
        I_list.append(i+1)
    I_list = str(I_list)
    O_list = []
    for i in range(O_degree):
        O_list.append(i+1)
    O_list =str(O_list)
    Note=open('./RD-Gen_user/fan_in_fan_out.yaml',mode='w')
    # The following words are the control instructions for the RD-GEN tool
    fan_in_fan_out_setting = 'Seed: '+seed+'\n'+'Number of DAGs: '+'1'+'\n'+'Graph structure:\n'+'  Generation method: "Fan-in/Fan-out"\n'+'  Number of nodes:\n'+'      Fixed: '+str(n)+'\n'+'  In-degree:\n'+'      Random: '+I_list+'\n'+'  Out-degree:\n'+'      Random: '+O_list+'\n'+'  Number of source nodes:\n'+'      Fixed: '+str(ns)+'\n'+'  Number of sink nodes:\n'+'      Fixed: '+str(ne)+'\n'+'  Ensure weakly connected: True\n'+'\n'+'Properties:\n'+'  Execution time:\n'+'      Random: (1, 50, 1)\n'+'\n'+'Output formats:\n'+'  Naming of combination directory: "Abbreviation"\n'+'  DAG:\n'+'      YAML: True\n'+'      JSON: False\n'+'      XML: False\n'+'      DOT: False\n'+'  Figure:\n'+'      Draw legend: False\n'+'      PNG: True\n'+'      SVG: False\n'+'      EPS: False\n'+'      PDF: False\n'
    Note.write(fan_in_fan_out_setting)
    Note.close()
    command = 'python ./RD-Gen_user/run_generator.py -c ./RD-Gen_user/fan_in_fan_out.yaml'
    run(command, shell = True)
    return

# Read the dag_0.yaml file and output the adjacency matrix of the graph
def read_RD_GEN_DAG(n):
    M = []
    for i in range(n):
        m = []
        for j in range(n):
            m.append(0)
        M.append(m)
    with open('./RD-Gen_user/DAGs/DAGs/dag_0.yaml', 'r') as f:
        while True:
            line = f.readline()
            line = line.split()
            if line[0] == 'multigraph:':
                break
            if line[0] == '-':
                pre = int(line[2])
            elif line[0] == 'target:':
                suc = int(line[1])
                M[pre][suc] = 1
    return M


# Generate task period probabilistically
def get_T():
    x = random.randint(1, 85)
    if x <= 30:
        return 100
    elif x <= 60:
        return 200
    elif x <= 81:
        return 500
    else:
        return 1000


# The UUniFast algorithm is used to convert a value Sum into the sum of n evenly distributed values
def UUnifast(n, Sum):
    U = []
    sumU = Sum
    for i in range(0, n - 1):
        nextSumU = sumU * random.random()**(1 / (n - i))
        U.append(sumU - nextSumU)
        sumU = nextSumU
    U.append(sumU)
    return U


def custom_format_json(data):
    json_str = json.dumps(data)

    json_str = json_str.replace('[', '[\n  ', 1)

    json_str = json_str.replace('],', '],\n  ')

    json_str = json_str.replace(']]', ']\n]')

    return json_str


def generate_and_save_dags(num_dags, n, ns, ne, O_degree, I_degree, sumU, Rate, output_file):
    task_data = []
    edge_data=[]
    v_no=0
    e_no=0
    D=[]
    for i in range(num_dags):
        dag = initDAG(n, ns, ne, O_degree, I_degree, sumU, Rate)
        dc = []
        for c in dag.cp:
            temp = []
            for x in c:
                x=x+n*i
                temp.append(x)
            dc.append(temp)
        D.append(dc)
        for va,v in enumerate(dag.V):
            dag_info = {
                'alias_name':f"runnableTask_{v_no}",
                'Period':v.T,
                'ET':v.WCET,
                'SWC_alias': f"swc_{i}",
                "Core_id":"",
            }
            for ea,e in enumerate(dag.M[va]):
                if e==1&ea!=va:
                    edge_info = {
                        'alias_name': f"edge_{e_no}",
                        "Src_alias":f"runnableTask_{v_no}",
                        "Dst_alias":f"runnableTask_{ea-va+v_no}",
                        "Data":0,
                    }
                    e_no+=1
                    edge_data.append(edge_info)
            v_no+=1
            task_data.append(dag_info)

    dags_df = pd.DataFrame(task_data)
    edge_df = pd.DataFrame(edge_data)
    with pd.ExcelWriter(output_file, mode='a', if_sheet_exists='replace') as writer:
        dags_df.to_excel(writer, sheet_name='RunnableTasks', index=False)
    with pd.ExcelWriter(output_file, mode='a', if_sheet_exists='replace') as writer:
        edge_df.to_excel(writer, sheet_name='Edges', index=False)
    with open(f'{output_file}.json', 'w', encoding='utf-8') as f:
        f.write(custom_format_json(D))
# 主程序
if __name__ == "__main__":
    for i in range(0,1000):
        num_dags = random.randint(3,10)
        n = random.randint(5,15)  
        ns = 1  
        ne = 1  
        O_degree = 3  
        I_degree = 3  
        sumU = 0.2/num_dags  
        Rate = 0.5  
        output_file = f"DAG/u2/num_dags{i}.xlsx"  # 输出 Excel 文件名

        if not os.path.exists(output_file):
            with pd.ExcelWriter(output_file, mode='w') as writer:
                pd.DataFrame().to_excel(writer, sheet_name='EmptySheet', index=False)

    # 生成 DAG 并写入 Excel
        generate_and_save_dags(num_dags, n, ns, ne, O_degree, I_degree, sumU, Rate, output_file)
# n: total number of nodes, ns: number of source nodes, ne: number of terminal nodes, O_degree/I_degree: maximum in-out degree, sumU: total utilization, Rate: critical path factor
# if __name__ == "__main__":
#     rwriter = pd.ExcelWriter("runnable-random.xlsx",sheet_name="RunnableTasks")
#     ewriter = pd.read_excel("runnable-dag.xlsx", sheet_name="Edges")



