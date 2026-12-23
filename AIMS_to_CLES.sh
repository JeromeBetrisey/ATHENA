#!/bin/bash

#=======================================
# Credits and explanations
#=======================================
# @ Jérôme Bétrisey
# This file is part of ATHENA (GNU GPL v3 or later, see LICENSE).

# Usage: ./AIMS_to_CLES.sh <target> <ResType>   (ResType: MCMC, STAT, BEST_GRID or RESULTS_BIG)
#
# From the AIMS results of a target, this script computes the CLES evolutionary sequence,
# selects the optimal model (radius matching, then lowest chi2 of the echelle diagram with
# the BG2 surface correction) and produces its structure and oscillation files (LOSC) for
# the inversions. The steps to run are selected in config.sh.

#==================================
# Configuration
#==================================
# all the user options are set in config.sh
CONFIG=${ATHENA_CONFIG:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/config.sh}
if [[ ! -f "$CONFIG" ]]; then
    echo "*** Error: configuration file not found: $CONFIG ***"
    echo "-> set ATHENA_CONFIG to the absolute path of config.sh"
    exit 1
fi
source "$CONFIG"
CmdArgs="$*"
target=$1
ResType=$2


#==================================
# Warnings
#==================================
# check number of arguments
if [[ ! $# -eq 2 ]] ; then
    echo '*** Error: invalid command line ***'
    echo '-> valid command lines: ./AIMS_to_CLES.sh ModelName MCMC'
    echo '                        ./AIMS_to_CLES.sh ModelName STAT'
    echo '                        ./AIMS_to_CLES.sh ModelName BEST_GRID'
    echo '                        ./AIMS_to_CLES.sh ModelName RESULTS_BIG'
    exit 1
fi

# check first argument
# NB: "-" separates the target name from the model number in the file names
if [[ -z $target || $target == *-* || $target == */* ]]; then
    echo "*** Error: invalid target name '$target' (the characters - and / are not allowed) ***"
    exit 1
fi
if [[ ! -d "$root/$target" ]]; then
    echo "*** Error: the folder $root/$target does not exist ***"
    exit 1
fi

# check second argument
case $ResType in
    MCMC|STAT|BEST_GRID|RESULTS_BIG) ;;
    *)  echo '*** Error: invalid ResType argument ***'
        echo '-> valid arguments: MCMC, STAT, BEST_GRID, RESULTS_BIG'
        exit 1 ;;
esac


#======================================
# Main program
#======================================

# access the host directory
path=$root/$target
cd "$path" || exit 1


#========================
# Setup
#========================
# default values
DiagFolder=Diagnostics         # name of the folder that contains the diagnostic files
OptionsFile=Options            # configuration used for each run (appended)
SafetyFile=Safety              # name of the file with the status of the runs (OK, warnings, errors)
CheckFile=Checks
SeqFolder=Sequence
ScriptName=AIMS_to_CLES
# NB: the steps to run are selected in config.sh

# create diagnostic files
mkdir -p "$DiagFolder/current"
BaseDir=$path/$DiagFolder/current
touch "$BaseDir/$OptionsFile" "$BaseDir/$SafetyFile"

# create sequence folder
mkdir -p "$SeqFolder"
SeqDir=$path/$SeqFolder
FreqFolder=$SeqDir/${target}-freq


#========================
# Error handling
#========================
CurrentStep=setup
nb_warnings=0

# write a line in the Safety file
log_safety() {
    echo "$(date +'%d.%m.%Y-%H:%M:%S') | $ScriptName | $1" >> "$BaseDir/$SafetyFile"
}

# stop the script with an error message (also written in the Safety file)
fail() {
    echo "*** Error ($CurrentStep): $1 ***"
    log_safety "FAILED ($CurrentStep): $1"
    exit 1
}

# warning (also written in the Safety file)
warn() {
    echo "WARNING ($CurrentStep): $1"
    log_safety "WARNING ($CurrentStep): $1"
    ((++nb_warnings))
}

# check that a file exists
require_file() {
    [[ -f "$1" ]] || fail "required file not found: $1${2:+ ($2)}"
}

# number of the model selected for the structure and the checks (4 digits)
get_selected_model() {
    if [[ $use_last_seq_model == true ]]; then
        nb_selected=$("$Python" "$ATHENA_root/utilities.py" LastModelInSeq "$SeqDir/" "$target") \
            || fail "LastModelInSeq failed"
    else
        require_file "$SeqDir/echelle_optimal_number" "find_optimal_echelle=true required"
        nb_selected=$(head -n 1 "$SeqDir/echelle_optimal_number")
    fi
    [[ $nb_selected =~ ^[0-9]{4}$ ]] || fail "invalid model number: '$nb_selected'"
}


# write the configuration used for this run in the Options file (reproducibility)
write_options() {
    {
        echo "=================================================="
        echo "$(date +'%d.%m.%Y-%H:%M:%S') | $ScriptName | arguments: $CmdArgs"
        echo "ATHENA version: $(head -n 1 "$ATHENA_root/VERSION" 2>/dev/null || echo unknown)"
        echo "config: $CONFIG"
        echo "--------------------------------------------------"
        local var
        for var in $(grep -oE '^[A-Za-z_][A-Za-z0-9_]*=' "$CONFIG" | tr -d '='); do
            echo "$var=${!var}"
        done
        echo
    } >> "$BaseDir/$OptionsFile"
}


#========================
# Check the options
#========================
CurrentStep=options
for opt in make_obs_file make_cmd_file use_AIMS_age run_CLES isolate_PMS compress_PMS suppress_PMS \
           find_optimal_seq_model compute_frequencies recompute_frequencies find_optimal_echelle \
           use_last_seq_model produce_optimal_structure_FitNu check_endMS check_modeID; do
    [[ ${!opt} == true || ${!opt} == false ]] || fail "$opt must be true or false in config.sh (got '${!opt}')"
done
[[ $lmax =~ ^[0-9]+$ ]]              || fail "lmax must be a non-negative integer in config.sh"
[[ $EchelleBallRadius =~ ^[0-9]+$ ]] || fail "EchelleBallRadius must be a non-negative integer in config.sh"

# dependencies between the options
if [[ $suppress_PMS == true && $compress_PMS == false ]]; then
    fail "suppress_PMS=true requires compress_PMS=true"
fi
if [[ $run_CLES == true && $isolate_PMS == false && $compress_PMS == true ]]; then
    warn "compress_PMS=true has no effect when isolate_PMS=false"
fi
if [[ $compute_frequencies == true && $find_optimal_seq_model == false ]]; then
    fail "compute_frequencies=true requires find_optimal_seq_model=true"
fi
if [[ $find_optimal_echelle == true && $surf_prescription != BG2 ]]; then
    fail "find_optimal_echelle=true requires surf_prescription=BG2"
fi
if [[ $use_last_seq_model == true && $use_AIMS_age == false ]]; then
    fail "use_last_seq_model=true requires use_AIMS_age=true"
fi
# a new CLES sequence makes the results of the previous runs outdated
if [[ $run_CLES == true ]]; then
    if [[ $find_optimal_echelle == true && $compute_frequencies == false ]]; then
        fail "run_CLES=true and find_optimal_echelle=true require compute_frequencies=true (the existing frequency files belong to the previous sequence)"
    fi
    if [[ $use_last_seq_model == false && $find_optimal_echelle == false && \
          ( $produce_optimal_structure_FitNu == true || $check_modeID == true ) ]]; then
        fail "run_CLES=true requires find_optimal_echelle=true or use_last_seq_model=true (echelle_optimal_number belongs to the previous sequence)"
    fi
    if [[ $compute_frequencies == true && $recompute_frequencies == false ]]; then
        recompute_frequencies=true
        echo "-> run_CLES=true: the frequency files are recomputed (recompute_frequencies forced to true)"
    fi
fi


write_options    # effective options (after the checks above)


#==============================
# Write observed frequencies
#==============================
if [[ $make_obs_file == true ]]; then
    CurrentStep=make_obs_file
    echo '-- Writing file with observed frequencies'
    if [[ -f "${target}-freq-obs.txt" ]]; then
        echo "-> ${target}-freq-obs.txt already exists and is kept"
    else
        "$Python" "$ATHENA_root/make_obs_file.py" "$target" || fail "make_obs_file.py failed"
    fi
    echo
fi

#========================
# Write cmd file
#========================
if [[ $make_cmd_file == true ]]; then
    CurrentStep=make_cmd_file
    echo '-- Writing cmd file of CLES'
    [[ -d "${target}_AIMS" ]] || fail "AIMS folder not found: $path/${target}_AIMS"
    cd "${target}_AIMS"
    "$Python" "$ATHENA_root/utilities.py" AIMS_to_CLES "$ResType" "$SeqDir/${target}.cmd" "$surf_prescription" \
        "$use_AIMS_age" "$CmdTemplate" "$MaxAgeDefault" || fail "the cmd file could not be written"
    echo '-> cmd file was written'
    echo '-> radius file was written'
    if [[ $surf_prescription != "None" ]]; then
        echo '-> surface effects data was written'
    fi
    echo
    cd "$path"
fi

#========================
# Run CLES
#========================
if [[ $run_CLES == true ]]; then
    CurrentStep=run_CLES
    echo '-- Running CLES'
    echo
    cd "$SeqDir"
    SeqName=$target
    require_file "${SeqName}.cmd" "make_cmd_file=true required"

    # refuse to mix the new sequence with the files of a previous one: CLES does not
    # remove the models of a previous (longer) sequence, and the PMS archive or the
    # frequency files would be outdated. Nothing is deleted automatically.
    old_files=$(compgen -G "${SeqName}-[0-9][0-9][0-9][0-9].dat"; compgen -G "${SeqName}-atm-*"; \
                compgen -G "PMS_models*"; compgen -G "${SeqName}-freq/*")
    if [[ -n $old_files ]]; then
        nb_old=$(echo "$old_files" | wc -l | tr -d ' ')
        echo "Files of a previous CLES sequence found in $SeqDir ($nb_old files), e.g.:"
        echo "$old_files" | head -n 5 | sed 's/^/    /'
        fail "a previous CLES sequence exists in $SeqDir. Rename or move this folder before running CLES again (make_cmd_file=true recreates the cmd file), or set run_CLES=false"
    fi

    # select the cles version
    rm -f cles-version
    select-cles "$ClesVersion" || fail "select-cles $ClesVersion failed"

    # initialise sequence with haya
    haya "$SeqName"
    [[ -f "${SeqName}-0000.dat" ]] || fail "haya failed: ${SeqName}-0000.dat not found"

    # launch sequence with cles
    cles "$SeqName"
    summary "$SeqName"
    require_file "${SeqName}-sum.txt" "cles or summary failed, see ${SeqName}-cles.log"

    # isolate PMS and compress it to save storage space
    if [[ $isolate_PMS == true ]]; then
        echo '-- Isolating PMS'
        "$Python" "$ATHENA_root/IsolatePMS.py" "$SeqName" "$PMS_Xc_threshold" || fail "IsolatePMS.py failed"
        echo

        # compress/suppress PMS folder
        if [[ $compress_PMS == true ]]; then
            if [[ $suppress_PMS == false ]]; then
                echo '-- Compressing PMS'
                tar -czf PMS_models.tar.gz PMS_models || fail "compression of PMS_models failed (folder kept)"
                rm -r PMS_models
                echo '-> PMS was compressed'
            else
                echo '-- Suppressing PMS'
                rm -r PMS_models
                echo '-> PMS was suppressed'
            fi
        fi
    fi

    # exit sequence folder
    cd "$path"
fi


#===================================================
# Find optimal sequence model (based on radius)
#===================================================
if [[ $find_optimal_seq_model == true ]]; then
    CurrentStep=find_optimal_seq_model
    echo '-- Finding optimal model in evolutionary sequence (based on radius)'
    cd "$SeqDir"
    require_file "${target}-sum.txt"
    require_file "${target}_AIMS_radius" "make_cmd_file=true required"
    nb_optimal=$("$Python" "$ATHENA_root/utilities.py" Match_radius "$target" "$RadiusTolerance" "$PMS_Xc_threshold") \
        || fail "Match_radius failed"

    if [[ $nb_optimal == Issue_empty_pos ]]; then
        warn "no model of the main sequence matches the AIMS radius (the optimal model might be after the end of the CLES sequence), the last model is used instead"
        nb_optimal=$("$Python" "$ATHENA_root/utilities.py" LastModelInSeq "$SeqDir/" "$target") \
            || fail "LastModelInSeq failed"
    fi
    [[ $nb_optimal =~ ^[0-9]+$ ]] || fail "invalid optimal model number: '$nb_optimal'"
    echo "-> number in evolutionary sequence: $nb_optimal"

    # window of models around the optimal model
    # NB: 10# forces base 10, otherwise bash reads zero-padded numbers (e.g. 0470) as octal
    nb_min=$((10#$nb_optimal - EchelleBallRadius))
    nb_max=$((10#$nb_optimal + EchelleBallRadius))
    echo
    cd "$path"
fi

#===================================================
# Compute frequencies around optimal sequence model
#===================================================
if [[ $compute_frequencies == true ]]; then
    CurrentStep=compute_frequencies
    echo '-- Computing frequencies around optimal model'
    echo "-> interval investigated: $nb_min $nb_max"
    cd "$SeqDir"
    mkdir -p "$FreqFolder"

    cnt=0
    cnt_kept=0
    cnt_failed=0
    for DatFile in "${target}"-[0-9][0-9][0-9][0-9].dat; do
        [[ -f "$DatFile" ]] || continue
        x=${DatFile#"${target}"-}
        x=${x%.dat}
        if (( 10#$x < nb_min || 10#$x > nb_max )); then
            continue
        fi

        # short names
        ModelName=${target}-${x}
        ModelNameAtm=${target}-atm-${x}

        # keep the existing frequency file
        if [[ $recompute_frequencies == false && -f "$FreqFolder/${ModelNameAtm}.freq" ]]; then
            ((++cnt_kept))
            continue
        fi

        # call CLES commands
        addatmos "${ModelName}.dat"
        cles2osc "${ModelNameAtm}.dat"

        # call LOSC commands
        targetfreqL42 "${ModelNameAtm}.mod" "$lmax"

        # move the frequency files into the dedicated host directory
        if [[ -f "${ModelNameAtm}.freq" ]]; then
            mv -f "${ModelNameAtm}.freq" "$FreqFolder/"
            ((++cnt))
        else
            warn "the frequencies of the model $x could not be computed"
            ((++cnt_failed))
        fi

        # remove unwanted files
        rm -f "${ModelNameAtm}.dat" "${ModelNameAtm}.mod"
    done
    echo
    echo "-> frequency files computed: $cnt ; existing files kept: $cnt_kept ; failed: $cnt_failed"
    echo
    (( cnt + cnt_kept > 0 )) || fail "no frequency file for the models $nb_min to $nb_max"

    # exit sequence folder
    cd "$path"
fi

#========================================================
# Find optimal sequence model (based on echelle diagram)
#========================================================
if [[ $find_optimal_echelle == true ]]; then
    CurrentStep=find_optimal_echelle
    echo '-- Finding optimal model in evolutionary sequence (based on echelle diagram)'
    [[ -d "$FreqFolder" ]] || fail "frequency folder not found: $FreqFolder (compute_frequencies=true required)"
    require_file "$path/${target}-freq-obs.txt" "make_obs_file=true required"

    # remove the result of a previous run
    rm -f "$SeqDir/echelle_optimal_number"

    # models taken into account: window around the optimal radius model if known, all the files otherwise
    window=()
    if [[ -n $nb_min ]]; then
        window=("$nb_min" "$nb_max")
    else
        echo "-> all the frequency files of $FreqFolder are used (find_optimal_seq_model=false)"
    fi

    cd "$FreqFolder"
    "$Python" "$ATHENA_root/utilities.py" Match_echelle "$path/${target}-freq-obs.txt" "$target" "$surf_prescription" \
        "${window[@]}" || fail "Match_echelle failed"
    require_file "$SeqDir/echelle_optimal_number" "not written by Match_echelle"
    cd "$path"
fi

#========================================================
# Make optimal structure
#========================================================
if [[ $produce_optimal_structure_FitNu == true ]]; then
    CurrentStep=produce_optimal_structure
    echo
    echo '-- Producing optimal structure (fitNu)'
    cd "$SeqDir"
    get_selected_model
    echo "-> model $nb_selected"
    require_file "${target}-${nb_selected}.dat"
    ModelNameAtm=${target}-atm-${nb_selected}

    addatmos "${target}-${nb_selected}.dat"
    model19 "${ModelNameAtm}.dat"
    cles2osc "${ModelNameAtm}.dat"
    targetfreqL42 "${ModelNameAtm}.mod" "$lmax"
    eig_calcL42 "${ModelNameAtm}.mod" "$lmax"
    for f in "${ModelNameAtm}.mod" "${ModelNameAtm}.freq" "${ModelNameAtm}.mod.eig"; do
        require_file "$f" "the optimal structure could not be produced"
    done

    cd "$path"
fi

#========================================================
# Run checks
#========================================================
# the Checks file only contains the results of the current run
if [[ $check_endMS == true || $check_modeID == true ]]; then
    rm -f "$SeqDir/$CheckFile"
fi

if [[ $check_endMS == true ]]; then
    CurrentStep=check_endMS
    echo
    echo '-- Checking end of MS'
    cd "$SeqDir"

    "$Python" "$ATHENA_root/CheckEndMS.py" "$target" "$EndAgeTolerance" | tee -a "$CheckFile"
    rc=${PIPESTATUS[0]}
    if (( rc != 0 )); then
        warn "CheckEndMS.py failed (exit code $rc), the end of the sequence was not checked"
    elif grep -q 'ERROR' "$CheckFile"; then
        warn "$(grep 'ERROR' "$CheckFile" | head -n 1)"
    fi
    echo "-> Diagnostic written in $CheckFile file"

    cd "$path"
fi

if [[ $check_modeID == true ]]; then
    CurrentStep=check_modeID
    echo
    echo '-- Checking mode identification'
    cd "$SeqDir"
    get_selected_model

    FreqFile=${target}-atm-${nb_selected}.freq
    require_file "$FreqFile" "produce_optimal_structure_FitNu=true required"
    "$Python" "$ATHENA_root/CheckModeID.py" "$FreqFile" "$lmax" | tee -a "$CheckFile"
    rc=${PIPESTATUS[0]}
    if (( rc != 0 )); then
        warn "CheckModeID.py failed (exit code $rc), the mode identification was not checked"
    elif ! tail -n 1 "$CheckFile" | grep -q 'consistent'; then
        warn "mode identification: $(tail -n 1 "$CheckFile")"
    fi
    echo "-> Diagnostic written in $CheckFile file"

    cd "$path"
fi


#========================
# Safety check
#========================
CurrentStep=end
log_safety "OK ($nb_warnings warning(s))"
