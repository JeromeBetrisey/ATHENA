#!/bin/bash

#=======================================
# Credits and explanations
#=======================================
# @ Jérôme Bétrisey
# This file is part of ATHENA (GNU GPL v3 or later, see LICENSE).

# Usage: ./CLES_to_InvKit.sh <target>
#
# From the optimal model selected by AIMS_to_CLES.sh, this script writes the files with the
# relative frequency differences (with and without the AIMS surface correction), moves them
# into the Inversions folder and runs the structural inversions with InversionKit.
# The steps to run are selected in config.sh.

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


#==================================
# Warnings
#==================================
# check number of arguments
if [[ ! $# -eq 1 ]] ; then
    echo '*** Error: invalid command line ***'
    echo '-> valid command lines: ./CLES_to_InvKit.sh ModelName'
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
DiagFolder=Diagnostics      # name of the folder that contains the diagnostic files
OptionsFile=Options         # configuration used for each run (appended)
SafetyFile=Safety           # name of the file with the status of the runs (OK, warnings, errors)
SeqFolder=Sequence
InvKitFolder=Inversions
ScriptName=CLES_to_InvKit
# NB: the steps to run are selected in config.sh

# create diagnostic files
mkdir -p "$DiagFolder/current"
BaseDir=$path/$DiagFolder/current
touch "$BaseDir/$OptionsFile" "$BaseDir/$SafetyFile"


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
for opt in use_last_seq_model make_DiffInvKit_files move_files use_new_structure run_inversion; do
    [[ ${!opt} == true || ${!opt} == false ]] || fail "$opt must be true or false in config.sh (got '${!opt}')"
done
if [[ ( $make_DiffInvKit_files == true || $run_inversion == true ) && $surf_prescription != BG2 ]]; then
    fail "make_DiffInvKit_files=true and run_inversion=true require surf_prescription=BG2"
fi
if [[ $move_files == false && $use_new_structure == true ]]; then
    warn "use_new_structure=true has no effect when move_files=false"
fi
if [[ $run_inversion == true && ! -f "$InversionKitJar" ]]; then
    fail "InversionKit jar not found: $InversionKitJar (see InversionKitJar in config.sh)"
fi

# effective options (after the checks above)
write_options

# folders
[[ -d "$SeqFolder" ]] || fail "sequence folder not found: $path/$SeqFolder (run AIMS_to_CLES.sh first)"
SeqDir=$path/$SeqFolder
mkdir -p "$InvKitFolder"
InvKitDir=$path/$InvKitFolder


#===========================
# Selected model
#===========================
CurrentStep=selected_model
cd "$SeqDir"
if [[ $use_last_seq_model == true ]]; then
    nb_optimal=$("$Python" "$ATHENA_root/utilities.py" LastModelInSeq "$SeqDir/" "$target") \
        || fail "LastModelInSeq failed"
else
    require_file "$SeqDir/echelle_optimal_number" "find_optimal_echelle=true required in AIMS_to_CLES.sh"
    nb_optimal=$(head -n 1 "$SeqDir/echelle_optimal_number")
fi
[[ $nb_optimal =~ ^[0-9]{4}$ ]] || fail "invalid model number: '$nb_optimal'"
ModelNameAtm=${target}-atm-${nb_optimal}
echo "-> model $nb_optimal"
echo

# file names
DiffFreqName=${ModelNameAtm}-DiffFreq.txt
SurfDiffFreqName=${ModelNameAtm}-SurfDiffFreq-${surf_prescription}.txt


#===========================
# Generate DiffInvKit files
#===========================
if [[ $make_DiffInvKit_files == true ]]; then
    CurrentStep=make_DiffInvKit_files
    echo '-- Generating files with relative frequency differences'
    Obsfile=$path/${target}-freq-obs.txt
    require_file "$Obsfile" "make_obs_file=true required in AIMS_to_CLES.sh"
    require_file "${ModelNameAtm}.freq" "produce_optimal_structure_FitNu=true required in AIMS_to_CLES.sh"

    # remove the results of a previous run
    rm -f "$DiffFreqName" "$SurfDiffFreqName"

    "$Python" "$ATHENA_root/utilities.py" Make_DiffInvKit_File "$Obsfile" "$ModelNameAtm" "$surf_prescription" \
        || fail "Make_DiffInvKit_File failed"
    require_file "$DiffFreqName" "not written by Make_DiffInvKit_File"
    require_file "$SurfDiffFreqName" "not written by Make_DiffInvKit_File"
fi

#===========================
# Move files into InvKitDir
#===========================
if [[ $move_files == true ]]; then
    CurrentStep=move_files
    FilesToMove=("$DiffFreqName" "$SurfDiffFreqName")
    if [[ $use_new_structure == true ]]; then
        FilesToMove+=("${ModelNameAtm}.mod" "${ModelNameAtm}.mod.eig")
    fi
    for f in "${FilesToMove[@]}"; do
        if [[ -f "$f" ]]; then
            mv -f "$f" "$InvKitDir/"
        elif [[ -f "$InvKitDir/$f" ]]; then
            echo "-> $f already in $InvKitFolder (previous run)"
        else
            fail "file not found: $SeqDir/$f"
        fi
    done
    echo
    echo '-> files were moved into inversion folder'
fi

# exit sequence folder
cd "$path"


#===========================
# Run inversion
#===========================
if [[ $run_inversion == true ]]; then
    CurrentStep=run_inversion
    echo
    echo '-- Running inversions'
    cd "$InvKitDir"

    ModFile=$InvKitDir/${ModelNameAtm}.mod
    EigFile=$InvKitDir/${ModelNameAtm}.mod.eig
    DiffFreqFile=$InvKitDir/$DiffFreqName
    SurfDiffFreqFile=$InvKitDir/$SurfDiffFreqName
    for f in "$ModFile" "$EigFile" "$DiffFreqFile" "$SurfDiffFreqFile"; do
        require_file "$f" "move_files=true required"
    done

    # surface effects evaluated by InversionKit
    #"$Java" -Xmx"$JavaMem" -jar "$InversionKitJar" "$ModFile" "$EigFile" "$DiffFreqFile" 1 rho
    "$Java" -Xmx"$JavaMem" -jar "$InversionKitJar" "$ModFile" "$EigFile" "$DiffFreqFile" 1 both \
        || fail "InversionKit failed (surface effects BG2 fitted by InversionKit)" # NB: 1=BG2
    "$Java" -Xmx"$JavaMem" -jar "$InversionKitJar" "$ModFile" "$EigFile" "$DiffFreqFile" 2 both \
        || fail "InversionKit failed (surface effects S2 fitted by InversionKit)"  # NB: 2=S2
    #"$Java" -Xmx"$JavaMem" -jar "$InversionKitJar" "$ModFile" "$EigFile" "$DiffFreqFile" 3 both # NB: 3=solar6

    # surface effects from AIMS
    "$Java" -Xmx"$JavaMem" -jar "$InversionKitJar" "$ModFile" "$EigFile" "$SurfDiffFreqFile" 0 both \
        || fail "InversionKit failed (surface effects from AIMS)"                  # NB: 0=no surf.
    cd "$path"
fi


#========================
# Safety check
#========================
CurrentStep=end
log_safety "OK ($nb_warnings warning(s))"
