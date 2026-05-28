This progream is intended to reproduce the main experimental results from the paper 'Ensuring Schedulability and End-to-end Latency in DAG-based Tasks for AUTOSAR'.

# Prerequisites
1. Python version 3.10 or higher with the following packages:
- Ghostscript, matplotlib
- networkx==2.6.3, pydot==1.4.2
- numpy>=1.22.0, schema>=0.7.5, PyYAML>=5.3.1
2. The latest Gurobi tool with the gurobipy package.
3. The latest graphviz tool.

### **Project Structure**

- `main.py`: The entry point of the program. It orchestrates the flow between allocation, timing analysis, and scheduling modules.
- `TaskAllocationModule.py`: Handles core assignment and initial schedulability testing. It uses ILP to balance core loads and resolves resource conflicts.
- `TaskTimingModule.py`: Analyzes task chains (data flow dependencies) and calculates timing gaps (J2J, JpJ) to determine optimal priorities.
- `TaskSchedulingModule.py`: Generates the final static scheduling tables based on the calculated priorities and allocations.

### **How to Run**

To conduct a full experiment from dataset generation to scheduling, please follow these steps:

**Step 1: Generate Test Dataset**
First, run the `DAG_Init.py` script to generate the input Excel file containing task definitions and dependencies.

python DAG_Init.py

- *Note: By default, this script is expected to generate an Excel file with sheets named "RunnableTasks" and "Edges", which is read by `main.py`.*

**Step 2: Execute Main Scheduling Algorithm**
After the dataset is generated, run the `main.py` script to perform task allocation and scheduling.

python main.py


