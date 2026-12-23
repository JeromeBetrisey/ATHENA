#!/bin/bash

#=======================================
# Credits and explanations
#=======================================
# @ Jérôme Bétrisey
# This file is part of ATHENA (GNU GPL v3 or later, see LICENSE).

# This script submits one Slurm job (sbatch) per target listed in $TargetsFile
# (see config.sh) for the selected task. Memory, time and the other Slurm
# options are set in config.sh.
#
# Usage: ./RunSbatch.sh AIMS_to_CLES
#        ./RunSbatch.sh CLES_to_InvKit


#=======================================
# Configuration
#=======================================
CONFIG=${ATHENA_CONFIG:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/config.sh}
if [[ ! -f "$CONFIG" ]]; then
    echo "*** Error: configuration file not found: $CONFIG ***"
    exit 1
fi
source "$CONFIG"
task=$1


#======================
# Warnings
#======================
LegalTasks=(AIMS_to_CLES CLES_to_InvKit)   # Supported tasks

if [[ $# -ne 1 ]]; then
    echo "*** Error: please specify the task ***"
    echo "-> valid command lines: ./RunSbatch.sh AIMS_to_CLES"
    echo "                        ./RunSbatch.sh CLES_to_InvKit"
    exit 1
fi

flag_wrong_task=true
for t in "${LegalTasks[@]}"; do
    if [[ $task == "$t" ]]; then
        flag_wrong_task=false
    fi
done
if [[ $flag_wrong_task == true ]]; then
    echo "*** Error: unrecognised task: $task ***"
    exit 1
fi

if [[ ! -f "$TargetsFile" ]]; then
    echo "*** Error: targets file not found: $TargetsFile (see config.sh) ***"
    exit 1
fi


#======================
# Sbatch options
#======================
if [[ $task == AIMS_to_CLES ]]; then
    mem=$Mem_AIMS_to_CLES
    time=$Time_AIMS_to_CLES
    extra_args=("$AIMS_ResType")
else
    mem=$Mem_CLES_to_InvKit
    time=$Time_CLES_to_InvKit
    extra_args=()
fi

opts=(--ntasks=1 --mem="$mem" --time="$time" --output="$SlurmOut" --error="$SlurmErr"
      --export=ALL,ATHENA_CONFIG="$CONFIG")
if [[ -n $SlurmPartition ]]; then
    opts+=(-p "$SlurmPartition")
fi
if [[ -n $SlurmMail ]]; then
    opts+=(--mail-type=END,FAIL --mail-user="$SlurmMail")
fi


#======================
# Submission
#======================
cnt=0
while read -r target || [[ -n $target ]]; do
    # skip empty lines and comments
    target=${target%%#*}
    target=$(echo "$target" | xargs)
    [[ -z $target ]] && continue

    echo "$target"
    sbatch "${opts[@]}" "$ATHENA_root/$task.sh" "$target" "${extra_args[@]}"
    ((++cnt))
done < "$TargetsFile"

echo "-> $task was submitted for $cnt target(s)"
