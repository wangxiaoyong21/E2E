from gurobipy import Model, GRB, quicksum
import math
import pandas as pd
import re
import matplotlib.pyplot as plt
import pickle
import os

def TaskTimingModule(xlsfilename):
    rlist = pd.read_excel(xlsfilename, sheet_name="RunnableTasks")
    elist = pd.read_excel(xlsfilename, sheet_name="Edges")
    tasks = rlist["alias_name"].tolist()
    execution_time = rlist["ET"].tolist()
    period = rlist["Period"].tolist()
    deadline = rlist["Period"].tolist()
    SWC = rlist["SWC_alias"].tolist()
    core = rlist["Core_id"].fillna(-1).tolist()
    core = [int(c) for c in core]
    M=1e6
    edge_name = elist["alias_name"].tolist()
    edge_Data = elist["Data"].tolist()
    edge_src = elist["Src_alias"].tolist()
    edge_dst = elist["Dst_alias"].tolist()
    hps=[]
    edgelist=[]
    for i in range(len(edge_name)):
        edgelist.append({"edge_name": edge_name[i], "Data": edge_Data[i], "Src_alias": edge_src[i], "Dst_alias": edge_dst[i]})
    src_aliases = {edge.get("edge_name"): edge.get("Src_alias") for edge in edgelist}
    dst_aliases = {edge.get("edge_name"): edge.get("Dst_alias") for edge in edgelist}

    period = [p for p in period]
    deadline = [d for d in deadline]


    nums = [int(m.group(1)) for val in SWC if (m := re.fullmatch(r"swc_(\d+)", val))]
    core_list = [[] for _ in range(max(nums)+1)]
    schedule=[[]for  _ in range(max(nums)+1)]
    filename = 'temp.txt'
    if os.path.exists(filename):
        os.remove(filename)


    def taskchain(edge_name,edge_data,edge_src,edge_dst):
        seen_edges = set()
        unique_edges = []

        for i in range(len(edge_src)):
            edge_pair = (edge_src[i], edge_dst[i])
            if edge_pair not in seen_edges:  
                seen_edges.add(edge_pair)
                unique_edges.append((edge_name[i], edge_data[i], edge_src[i], edge_dst[i]))

        edge_name, edge_data, edge_src, edge_dst = zip(*unique_edges)



        from collections import defaultdict


 
        graph = defaultdict(list)
        for i in range(len(edge_src)):
            graph[edge_src[i]].append(edge_dst[i])


        def dfs(current_node, current_chain, all_chains):
            current_chain.append(current_node)
            if current_node in graph:
                for next_node in graph[current_node]:
                    if next_node not in current_chain:
                        dfs(next_node, current_chain, all_chains)
            all_chains.append(list(current_chain))
            current_chain.pop()


        all_chains = []
        for node in edge_src:
            dfs(node, [], all_chains)


        unique_chains = []
        seen_chains = set()

        for chain in all_chains:
            chain_tuple = tuple(chain)
            if chain_tuple not in seen_chains:
                seen_chains.add(chain_tuple)
                unique_chains.append(chain)


        def is_subchain(chain1, chain2):
            if len(chain1) >= len(chain2):
                return False
            for i in range(len(chain2) - len(chain1) + 1):
                if chain2[i:i + len(chain1)] == chain1:
                    return True
            return False

        filtered_chains = []
        for chain in unique_chains:
            if not any(is_subchain(chain, other_chain) for other_chain in unique_chains if chain != other_chain):
                filtered_chains.append(chain)

        Chains=[]

        for i, chain in enumerate(filtered_chains, 1):
            Chains.append(chain)
        return Chains

    task_chains=taskchain(edge_name,edge_Data,edge_src,edge_dst)
    groups=[]

    for cn in range(max(nums)+1):
        start_time = {}  
        end_time = {}
        core_list[cn] = [i for i,_ in enumerate(SWC) if SWC[i]==f"swc_{cn}"]
        num_instances=[_ for _ in enumerate(tasks)]
        model = Model(f"runnable_to_core_allocation_{cn}")
        model.setParam('OutputFlag', 0)
        hyperperiod2 = math.lcm(*(period[i] for i in core_list[cn]))
        hps.append(hyperperiod2)
        for i in core_list[cn]:
            num_instances[i] = hyperperiod2 // period[i]
        for i in core_list[cn]:
            for j in range(num_instances[i]):
                start_time[(tasks[i], j)] = model.addVar(vtype=GRB.INTEGER, name=f"start_time_{tasks[i]}_{j}")
                end_time[(tasks[i], j)] = model.addVar(vtype=GRB.INTEGER, name=f"end_time_{tasks[i]}_{j}")
                model.addConstr(end_time[(tasks[i], j)] == start_time[(tasks[i], j)] + execution_time[i])
                model.addConstr(start_time[(tasks[i], j)] >= j * period[i])
                model.addConstr(end_time[(tasks[i], j)] <= (j + 1) * period[i])
                model.addConstr(end_time[(tasks[i], j)] <= (j + 1) * deadline[i])

        for i in core_list[cn]:
            for j in core_list[cn]:
                if i != j:
                    for k in range(num_instances[i]):
                        for l in range(num_instances[j]):
                            if (max(k * period[i], l * period[j]) <= min((k + 1) * period[i], (l + 1) * period[j])):
                                no_overlap = model.addVar(vtype=GRB.BINARY, name=f"no_overlap_{tasks[i]}_{k}_{tasks[j]}_{l}")
                                model.addConstr(
                                    end_time[(tasks[i], k)] <= start_time[(tasks[j], l)] + M * (1 - no_overlap)
                                )
                                model.addConstr(
                                    end_time[(tasks[j], l)] <= start_time[(tasks[i], k)] + M * no_overlap
                                )

        J2J_Gap = model.addVar(vtype=GRB.CONTINUOUS, name="J2J_Gap")
        JpJ_Gap = model.addVar(vtype=GRB.CONTINUOUS, name="JpJ_Gap")
        y = {}
        j2jl = {}
        dlj = 1
        num_dep_count = 0
        for i in core_list[cn]:
            for cnum, chain in enumerate(task_chains):
                for ctnum, ct in enumerate(chain):
                    if tasks[i] == ct and ctnum != 0:
                        for j in range(num_instances[i]):
                            time_i = j * period[i]
                            k = [k for k, t in enumerate(tasks) if chain[ctnum - 1] == t][0]
                            y[(tasks[i], j, cnum)] = model.addVars(math.ceil(period[i] / period[k]) + 1 + dlj,
                                                               vtype=GRB.BINARY, name="y")
                            rj = math.ceil(period[i] / period[k]) + dlj
                            if rj < 0:
                                rj = 0

                            if (math.floor(time_i / period[k]) > 0 or math.floor(time_i / period[k]) == dlj):
                                model.addConstr(sum(y[(tasks[i], j, cnum)][z] for z in range(0, rj)) == 1, "OnlyOneY")
                                model.addConstr(
                                    sum(end_time[(chain[ctnum - 1], z - dlj + math.floor(time_i / period[k]))] *
                                        y[(tasks[i], j, cnum)][z] for z in range(0, rj)) <= start_time[(tasks[i], j)]
                                )
                                model.addConstr(
                                J2J_Gap >= (start_time[(tasks[i], j)] - sum(
                                    end_time[(chain[ctnum - 1], z - dlj + math.floor(time_i / period[k]))] *
                                    y[(tasks[i], j, cnum)][z] for z in range(0, rj)))
                                )
                            elif (math.floor(time_i / period[k]) == 0 and dlj != 0):
                                model.addConstr(sum(y[(tasks[i], j, cnum)][z] for z in range(0, rj)) == 1, "OnlyOneY")
                                model.addConstr(
                                    sum(end_time[(chain[ctnum - 1], z - 1)] *
                                        y[(tasks[i], j, cnum)][z] for z in range(1, rj)) <= start_time[(tasks[i], j)] + M *
                                    y[(tasks[i], j, cnum)][0]

                                )
                                model.addConstr(
                                J2J_Gap >= start_time[(tasks[i], j)] - sum(
                                    end_time[(chain[ctnum - 1], z - 1)] * y[(tasks[i], j, cnum)][z]
                                    for z in range(1, rj)) - M * y[(tasks[i], j, cnum)][0]
                                )
                                model.addConstr(
                                    start_time[(chain[ctnum - 1], num_instances[k] - 1)] >= end_time[(tasks[i], j)] - M * (
                                                1 - y[(tasks[i], j, cnum)][0])
                                )
                                model.addConstr(
                                J2J_Gap >=  start_time[(tasks[i], j)] - end_time[
                                        (chain[ctnum - 1], num_instances[k] - 1)] + hyperperiod2 - M * (
                                                1 - y[(tasks[i], j, cnum)][0])
                                )
                        if tasks[i] == ct and ctnum != 0:
                            for j in range(num_instances[i]):
                                if j != 0:
                                    model.addConstr(
                                        JpJ_Gap>= start_time[(tasks[i],j)]-start_time[(tasks[i],j-1)]
                                    )
                                else:
                                    model.addConstr(
                                        JpJ_Gap>= start_time[(tasks[i],j)]-start_time[(tasks[i],num_instances[i]-1)]+hyperperiod2
                                    )
        model.setObjective(J2J_Gap, GRB.MINIMIZE)
        model.setParam('Threads', 16)
        model.Params.MIPGap = 0.05
        model.Params.TimeLimit = 1200
        model.optimize()

        if model.status == GRB.OPTIMAL or model.status == GRB.TIME_LIMIT:
            start=[]

            for j in core_list[cn]:
                for k in range(num_instances[j]):
                    start.append(((j,k),start_time[(tasks[j], k)].X))
            start_sorted = sorted(start, key=lambda x: x[1])
            start_sorted=[t[0] for t in start_sorted]
            groups.append(start_sorted)


        elif model.Status == GRB.INFEASIBLE:
            print("模型不可行，开始 IIS 分析...")
            model.computeIIS()
            model.write("model.ilp")

            print("\n以下是导致冲突的约束:") 
            for c in model.getConstrs():
                if c.IISConstr:
                    print(f"约束 {c} 是 IIS 的一部分")
        else:
            print("No optimal solution found.")
            return [],[]
    return groups,hps

