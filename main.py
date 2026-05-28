import TaskTimingModule
import TaskSchedulingModule
import TaskAllocationModule

filename = f""
num_cores = 3


all_groups, swc_groups = TaskAllocationModule.TaskAllocationModule(filename, num_cores)
groups, hps = TaskTimingModule.TaskTimingModule(filename)

if all_groups and swc_groups:
    for gi, group in enumerate(all_groups):
        TaskSchedulingModule.TaskSchedulingModule(
            filename, 
            groups, 
            group, 
            swc_groups[gi], 
            hps, 
            core_id=gi
        )