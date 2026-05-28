from fontTools.subset import usage
from gurobipy import Model, GRB, quicksum
import math
import re
import matplotlib.pyplot as plt
import pandas as pd
import os
import pickle
def save_group(group, filename):
    """
    追加保存一组 (task, k) 元组到文件。
    group: List[Tuple[task, k]]
    filename: 文件名
    """
    with open(filename, 'ab') as f:
        pickle.dump(group, f)


def TaskAllocationModule(xlsfilename,num_cores):
    mmax=-1
    mmin=101
    filename = 'alloc_temp.txt'
    if os.path.exists(filename):
        os.remove(filename)
    rlist = pd.read_excel(xlsfilename, sheet_name="RunnableTasks")
    tasks = rlist["alias_name"].tolist()
    execution_time = rlist["ET"].tolist()
    period = rlist["Period"].tolist()
    deadline = rlist["Period"].tolist()
    SWC = rlist["SWC_alias"].tolist()
    core = rlist["Core_id"].fillna(-1).tolist()
    core = [int(c) for c in core]
    M=1e6
    period = [p for p in period]
    deadline = [d for d in deadline]
    hyperperiod = math.lcm(*period)
    num_instances = [hyperperiod // p for p in period]
    model_a = Model("runnable_to_core_allocation")

    x = model_a.addVars(len(tasks), num_cores, vtype=GRB.BINARY, name="x")

    for i in range(len(tasks)):
        model_a.addConstr(quicksum(x[i, j] for j in range(num_cores)) == 1, name=f"task_{i}_assignment")
        if core[i] != -1:
            model_a.addConstr(x[i, core[i]] == 1, name=f"task_{i}_core_{core[i]}")
    for i in range(len(tasks)):
        for j in range(len(tasks)):
            if SWC[i] == SWC[j]:
                for k in range(num_cores):
                    model_a.addConstr(x[i, k] == x[j, k], name=f"task_{i}_swc_dependency")

    print("sum", sum(execution_time[i] * num_instances[i] for i in range(len(tasks))))
    print("hyperperiod", hyperperiod)

    core_loads = [sum(x[i, j] * (execution_time[i] * num_instances[i]) for i in range(len(tasks))) for j in
                  range(num_cores)]
    max_core_load = model_a.addVar(vtype=GRB.INTEGER, name="max_core_load")
    for j in range(num_cores):
        model_a.addConstr(core_loads[j] <= max_core_load)
    model_a.setObjective(max_core_load, GRB.MINIMIZE)

    model_a.setParam('OutputFlag', 0)
    model_a.optimize()

    core_list = [[] for _ in range(num_cores)]
    schedule=[[]for  _ in range(num_cores)]
    models = []
    flag=0
    while flag <num_cores:
        if model_a.status == GRB.OPTIMAL:
            for j in range(num_cores):
                print(f"core{j}")
                for i in range(len(tasks)):
                    if x[i, j].X > 0.5: 
                        core_list[j].append(i)
                        print(tasks[i])
                use=sum(x[i, j].X * (execution_time[i] * num_instances[i]) for i in range(len(tasks))) / hyperperiod*100
                mmin=min(use,mmin)
                mmax=max(use,mmax)

            for cn in range(num_cores):
                start_time = {}
                end_time = {}
                model = Model(f"runnable_to_core_allocation_{i}")
                hyperperiod2 = math.lcm(*(period[i] for i in core_list[cn]))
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
                                            end_time[(tasks[i], k)] <= start_time[(tasks[j], l)] + M * (1 - no_overlap),name=f"nonoverlap1_{i}_{j}_{cn}"
                                        )
                                        model.addConstr(
                                            end_time[(tasks[j], l)] <= start_time[(tasks[i], k)] + M * no_overlap,name=f"nonoverlap1_{i}_{j}_{cn}"
                                        )
                model.Params.TimeLimit = 1200
                model.setParam('OutputFlag', 0)
                model.optimize()

                if model.status == GRB.OPTIMAL:
                    for j in core_list[cn]:
                        for k in range(num_instances[j]):
                            start = start_time[(tasks[j], k)].X
                            end = start_time[(tasks[j], k)].X + execution_time[j]
                    flag+=1
                    print(flag)
                if model.Status == GRB.INFEASIBLE:
                    flag = 0
                    print("模型不可行，开始 IIS 分析...")
                    model.computeIIS()
                    pairs_seen = set()


                    def has_pair_occurred(a, b):
                        return (a, b) in pairs_seen or (b, a) in pairs_seen



                    def add_pair(a, b):
                        pairs_seen.add((a, b))
                    print("\n以下是导致冲突的约束:")
                    for c in model.getConstrs():
                        if c.IISConstr: 
                            pattern = r"nonoverlap[12]_(\d+)_(\d+)_(\d+)"
                            match = re.match(pattern, c.constrName)
                            if match:
                                i = int(match.group(1))
                                j = int(match.group(2))
                                cn = int(match.group(3))
                                if has_pair_occurred(i,j)==False:
                                    add_pair(i,j)
                                    for ca in range(0,num_cores):
                                        model_a.addConstr(x[i, ca] * x[j, ca] ==0, name=f"IIS_fix_{i}_{j}_{ca}")
                            print(f"约束 {c} 是 IIS 的一部分")
                    model_a.optimize()
                    core_list = [[] for _ in range(num_cores)]
                    schedule = [[] for _ in range(num_cores)]
                    models = []

                    print(flag)
                    break
        else:
            flag=num_cores+1
            print("No optimal solution found.")
    print(flag)
    if flag==num_cores:
        swc_list=[[]for _ in range(num_cores)]
        for i,c in enumerate(core_list):
            for j in c:
                match = re.search(r'swc_(\d+)', SWC[j])
                if match:
                    swc_list[i].append(int(match.group(1)))

        def dedup_keep_order(lst):
            seen = set()
            result = []
            for x in lst:
                if x not in seen:
                    seen.add(x)
                    result.append(x)
            return result

        unique_swc_list = [dedup_keep_order(sublist) for sublist in swc_list]
        print("可调度")
        print(mmax-mmin)
        return core_list,unique_swc_list
    else:
        print("No optimal solution found.")
        print("不可调度")
        return [],[]