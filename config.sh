#!/bin/bash

#=======================================
# Credits and explanations
#=======================================
# @ Jérôme Bétrisey
# This file is part of ATHENA (GNU GPL v3 or later, see LICENSE).

# Configuration file of ATHENA.
# This file is sourced by AIMS_to_CLES.sh, CLES_to_InvKit.sh and RunSbatch.sh.
# It is the only file a user should need to edit to adapt ATHENA to their setup.
#
# Note: when a script is submitted with sbatch, Slurm runs a copy of it, so the
# location of config.sh cannot be deduced from the script path. RunSbatch.sh
# therefore exports ATHENA_CONFIG (absolute path of this file) to the jobs.
# You can also set ATHENA_CONFIG yourself to use another configuration file.


#=======================================
# Paths and executables
#=======================================
# Folder containing the ATHENA scripts (default: folder of this config file).
# /!\ If you keep this config file outside the ATHENA folder, set an absolute path here.
ATHENA_root=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

# Folder containing one subfolder per target. Each target folder must contain:
#   - ${target}_AIMS/           : AIMS output folder
#   - ${target}-freq-obs.txt    : observed frequencies (created from the AIMS README
#                                 by make_obs_file.py if make_obs_file=true)
root=/path/to/your/targets

# Executables
Python=python3                                 # Python interpreter (numpy, pandas, matplotlib)
Java=java                                      # Java runtime for InversionKit
InversionKitJar=/path/to/InversionKit.jar      # InversionKit jar file (no-GUI version)
JavaMem=1024m                                  # maximal Java heap size (-Xmx)

# CLES version selected with select-cles (CLES and LOSC commands must be in the PATH)
ClesVersion=19.2.2


#=======================================
# Modelling options
#=======================================
lmax=2                         # maximal spherical degree
surf_prescription=BG2          # surface effects prescription. NB: only BG2 is currently
                               # supported downstream (echelle matching and inversions)
EchelleBallRadius=5            # number of models on each side of the optimal radius
                               # model for which the frequencies are computed
RadiusTolerance=0.01           # tolerance on the AIMS radius to find the optimal radius model [solar radius]
PMS_Xc_threshold=0.01          # a model with |Xc - Xc(first model)| < threshold is considered as PMS
EndAgeTolerance=0.001          # check_endMS: max relative difference between the final age and MaxAge

# CLES cmd file
CmdTemplate=$ATHENA_root/cles_template.cmd   # input physics of CLES (must match the AIMS grid)
MaxAgeDefault=50d9                           # MaxAge of CLES when use_AIMS_age=false [yr]


#=======================================
# AIMS_to_CLES.sh steps
#=======================================
# observed frequencies
make_obs_file=true             # write ${target}-freq-obs.txt from the AIMS README (an existing file is kept)
# cmd file
make_cmd_file=true
use_AIMS_age=true
# cles sequence
run_CLES=true
isolate_PMS=true
compress_PMS=true
suppress_PMS=false             # if true, compress_PMS=true required. /!\ irreversibly deletes the PMS models
# optimal model
find_optimal_seq_model=true    # based on stellar radius
compute_frequencies=true       # "ball" of models around best radius, find_optimal_seq_model=true required
recompute_frequencies=false    # if false, the existing frequency files of the ball are kept (faster, e.g. to
                               # enlarge EchelleBallRadius). Forced to true if run_CLES=true (new sequence)
find_optimal_echelle=true      # echelle diagram with best chi2, compute_frequencies=true required
use_last_seq_model=false       # if true, use the last model of the sequence (use_AIMS_age=true required)
produce_optimal_structure_FitNu=true
# checks
check_endMS=true
check_modeID=true


#=======================================
# CLES_to_InvKit.sh steps
#=======================================
make_DiffInvKit_files=true
move_files=true
use_new_structure=true
run_inversion=true


#=======================================
# Slurm options (RunSbatch.sh)
#=======================================
TargetsFile=$ATHENA_root/targets.txt   # one target per line (empty lines and # comments ignored)
AIMS_ResType=MCMC                      # AIMS result used by AIMS_to_CLES.sh: MCMC, STAT, BEST_GRID or RESULTS_BIG
SlurmPartition=                        # e.g. p4,p3 (empty: default partition)
SlurmMail=                             # mail for the END and FAIL flags (empty: no mail)
SlurmOut=slurm-%j.out                  # output file
SlurmErr=slurm-%j.err                  # error file
Mem_AIMS_to_CLES=3G
Time_AIMS_to_CLES=06:00:00
Mem_CLES_to_InvKit=3G
Time_CLES_to_InvKit=01:00:00
