from gurobipy import Model, GRB, quicksum
import math
import matplotlib.pyplot as plt
import pandas as pd
import pickle
import json
from collections import defaultdict

def TaskSchedulingModule(xlsfilename,groups,all_group,swc_group,hps,core_id=0):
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

    edgelist=[]
    for i in range(len(edge_name)):
        edgelist.append({"edge_name": edge_name[i], "Data": edge_Data[i], "Src_alias": edge_src[i], "Dst_alias": edge_dst[i]})
    src_aliases = {edge.get("edge_name"): edge.get("Src_alias") for edge in edgelist}
    dst_aliases = {edge.get("edge_name"): edge.get("Dst_alias") for edge in edgelist}
    period = [p for p in period]
    deadline = [d for d in deadline]

    hyperperiod=math.lcm(*(period[i] for i in all_group))
    num_instances = [hyperperiod // p for p in period]
    swc_instances = [hyperperiod // hp for hp in hps]
    def taskchain(edge_name,edge_data,edge_src,edge_dst):
        seen_edges = set()
        unique_edges = []

        for i in range(len(edge_src)):
            edge_pair = (edge_src[i], edge_dst[i])
            if edge_pair not in seen_edges:
                seen_edges.add(edge_pair)
                unique_edges.append((edge_name[i], edge_data[i], edge_src[i], edge_dst[i]))

        edge_name, edge_data, edge_src, edge_dst = zip(*unique_edges)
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
    def plot_schedule(schedule):
        task_positions = {tasks[task]: i for i, task in enumerate(all_group)}
        plt.figure(figsize=(100, 50))
        for entry in schedule:
            task = entry["task"]
            instance = entry["instance"]
            start = entry["start"]
            end = entry["end"]
            plt.barh(task_positions[task], end - start, left=start, height=0.4, label=f"{task}")


            if task in dst_aliases.values():
                edge_name = [key for key, value in dst_aliases.items() if value == task]
                for edge in edge_name:
                    src_task = src_aliases[edge]
                    filtered_schedule = [entry for entry in schedule if entry["task"] == src_task and entry["end"] <= start]
                    if(len(filtered_schedule)):
                        plt.plot([filtered_schedule[len(filtered_schedule)-1]["end"], start],[task_positions[filtered_schedule[len(filtered_schedule)-1]["task"]], task_positions[task]],  linewidth=0.5,color='black', linestyle='--')

        plt.xlabel("Time")
        plt.ylabel("Tasks")
        plt.yticks(range(len(all_group)),[tasks[task] for task in all_group])
        plt.title(f"Core Scheduling Table ")
        plt.grid(axis="x", linestyle="--", alpha=1)

        plt.tight_layout()
        plt.savefig(f"core.svg", dpi=300, format="svg")
        plt.show()

    task_chains=taskchain(edge_name,edge_Data,edge_src,edge_dst)
    start_time = {}  
    end_time = {}
    model = Model(f"runnable_to_core_allocation_")
    for i in all_group:
        for j in range(num_instances[i]):
            start_time[(tasks[i], j)] = model.addVar(vtype=GRB.INTEGER, name=f"start_time_{tasks[i]}_{j}")
            end_time[(tasks[i], j)] = model.addVar(vtype=GRB.INTEGER, name=f"end_time_{tasks[i]}_{j}")
            model.addConstr(end_time[(tasks[i], j)] == start_time[(tasks[i], j)] + execution_time[i])
            model.addConstr(start_time[(tasks[i], j)] >= j * period[i])
            model.addConstr(end_time[(tasks[i], j)] <= (j + 1) * period[i])
            model.addConstr(end_time[(tasks[i], j)] <= (j + 1) * deadline[i])

    for i in all_group:
        for j in all_group:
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

    for swc in swc_group:
        for p in range(swc_instances[swc]):

            for i,job in enumerate(groups[swc]):
                instanceInSWC=hps[swc]//period[job[0]]
                instanceInSWC1=hps[swc]//period[groups[swc][i-1][0]]
                if swc==40:
                    print(job,",",groups[swc][i][1],",",instanceInSWC,",",p)
                if i==0:
                    if p!=0:
                        model.addConstr(start_time[(tasks[groups[swc][i][0]], groups[swc][i][1] + p * instanceInSWC)] >= p*hps[swc])
                        model.addConstr(
                            JpJ_Gap >= end_time[(tasks[groups[swc][i][0]], groups[swc][i][1] + p * instanceInSWC)] - p*hps[swc])
                else:
                    model.addConstr(start_time[(tasks[groups[swc][i][0]], groups[swc][i][1]+p*instanceInSWC)] >= end_time[(tasks[groups[swc][i-1][0]], groups[swc][i-1][1]+p*instanceInSWC1)])
                    model.addConstr(J2J_Gap>=start_time[(tasks[groups[swc][i][0]], groups[swc][i][1]+p*instanceInSWC)] - end_time[(tasks[groups[swc][i-1][0]], groups[swc][i-1][1]+p*instanceInSWC1)])

    model.setObjective(J2J_Gap, GRB.MINIMIZE)
    model.setParam('Threads', 16)
    model.Params.MIPGap = 0.05
    model.Params.TimeLimit = 1200
    model.optimize()

    if model.status == GRB.OPTIMAL or model.status == GRB.TIME_LIMIT:
        schedule = []

        json_data = {
            "hyperperiod_ms": float(hyperperiod),
            "core_id": core_id,
            "jobs": []
        }

        for j in all_group:
            for k in range(num_instances[j]):
                start = start_time[(tasks[j], k)].X
                end = start_time[(tasks[j], k)].X + execution_time[j]
                offset = k * period[j]

                print(f"{tasks[j]} Job {k}: Start at {start}, End at {end}")
                schedule.append({"task": tasks[j], "instance": k, "start": start, "end": end})

                json_data["jobs"].append({
                    "task_id": tasks[j],
                    "instance_id": k,
                    "offset_ms": float(offset),
                    "start_time_ms": float(start)
                })

        json_data["jobs"] = sorted(json_data["jobs"], key=lambda x: x["start_time_ms"])

        json_filename = f"ilp_schedule_core_{core_id}.json"
        with open(json_filename, "w", encoding="utf-8") as f:
            json.dump(json_data, f, indent=4)
        print(f"Core {core_id} 静态调度表已成功导出至: {json_filename}")

        plot_schedule(schedule)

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


