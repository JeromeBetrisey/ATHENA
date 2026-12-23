# CLES cmd template used by ATHENA (see CmdTemplate in config.sh)
#
# The input physics must be consistent with the grid used in AIMS.
# Mass, X, Z, MaxAge and AlphaOver are set automatically from the AIMS results
# and must NOT be defined here. Lines starting with # are ignored.
#
# Example below: AGSS09 physics with a solar-calibrated mixing length.

AlphaConv=0.20515364473624782E+01
Atmos=atmos.val.free.opal.agss09
Diff=5
EOS=eos.free.agss09
Opac=opac.opal.agss09
Metal=metal.agss09
GradUnder=rad
GradOver=rad
Dturb=0
Nexpo=-0.5
Dct=-10
MixSurf=1
Env=1
#GridFactor=0.8
#TimeStepFactor=0.7
