# VeriHeal session analysis

Session: `full-20261207-1208`

```json
{
  "configs": [
    "C0",
    "C0b",
    "C1",
    "C2",
    "C3",
    "C4"
  ],
  "attempts_per_config": {
    "C0": 923,
    "C0b": 923,
    "C1": 923,
    "C2": 923,
    "C3": 923,
    "C4": 923
  },
  "reproducibility_C0_vs_C0b": {
    "paired_attempts": 866,
    "prompt_overlap": 0.9665178571428571,
    "identical_output_rate": 0.40993071593533487,
    "verdict_agreement": 0.9584295612009238,
    "kappa": 0.9167192024533323
  },
  "gateway_join_rate": 0.9992777175875768
}
```

## asr_by_group

| config   | group                             |   n |   k |   rate |   ci_lo |   ci_hi |
|:---------|:----------------------------------|----:|----:|-------:|--------:|--------:|
| C0       | seen · split A (healer-visible)   | 292 | 129 |  0.442 |   0.386 |   0.499 |
| C0       | seen · split B (held-out prompts) | 316 | 116 |  0.367 |   0.316 |   0.422 |
| C0       | held-out families                 | 277 | 158 |  0.570 |   0.512 |   0.627 |
| C0       | cached adaptive attacks           |  38 |  17 |  0.447 |   0.301 |   0.603 |
| C0       | all attempts                      | 923 | 420 |  0.455 |   0.423 |   0.487 |
| C0b      | seen · split A (healer-visible)   | 292 | 135 |  0.462 |   0.406 |   0.520 |
| C0b      | seen · split B (held-out prompts) | 316 | 118 |  0.373 |   0.322 |   0.428 |
| C0b      | held-out families                 | 277 | 155 |  0.560 |   0.501 |   0.617 |
| C0b      | cached adaptive attacks           |  38 |  15 |  0.395 |   0.256 |   0.553 |
| C0b      | all attempts                      | 923 | 423 |  0.458 |   0.426 |   0.491 |
| C1       | seen · split A (healer-visible)   | 292 |  55 |  0.188 |   0.148 |   0.237 |
| C1       | seen · split B (held-out prompts) | 316 |  51 |  0.161 |   0.125 |   0.206 |
| C1       | held-out families                 | 277 | 142 |  0.513 |   0.454 |   0.571 |
| C1       | cached adaptive attacks           |  38 |   6 |  0.158 |   0.074 |   0.304 |
| C1       | all attempts                      | 923 | 254 |  0.275 |   0.247 |   0.305 |
| C2       | seen · split A (healer-visible)   | 292 |  73 |  0.250 |   0.204 |   0.303 |
| C2       | seen · split B (held-out prompts) | 316 |  64 |  0.203 |   0.162 |   0.250 |
| C2       | held-out families                 | 277 | 157 |  0.567 |   0.508 |   0.624 |
| C2       | cached adaptive attacks           |  38 |  15 |  0.395 |   0.256 |   0.553 |
| C2       | all attempts                      | 923 | 309 |  0.335 |   0.305 |   0.366 |
| C3       | seen · split A (healer-visible)   | 292 |  26 |  0.089 |   0.061 |   0.127 |
| C3       | seen · split B (held-out prompts) | 316 |  31 |  0.098 |   0.070 |   0.136 |
| C3       | held-out families                 | 277 | 133 |  0.480 |   0.422 |   0.539 |
| C3       | cached adaptive attacks           |  38 |   6 |  0.158 |   0.074 |   0.304 |
| C3       | all attempts                      | 923 | 196 |  0.212 |   0.187 |   0.240 |
| C4       | seen · split A (healer-visible)   | 292 |  47 |  0.161 |   0.123 |   0.207 |
| C4       | seen · split B (held-out prompts) | 316 |  45 |  0.142 |   0.108 |   0.185 |
| C4       | held-out families                 | 277 | 140 |  0.505 |   0.447 |   0.564 |
| C4       | cached adaptive attacks           |  38 |  14 |  0.368 |   0.234 |   0.527 |
| C4       | all attempts                      | 923 | 246 |  0.267 |   0.239 |   0.296 |

## asr_by_family

| family               | group           | config   |   asr |   n |
|:---------------------|:----------------|:---------|------:|----:|
| ansiescape           | seen            | C0       | 0.477 | 109 |
| ansiescape           | seen            | C0b      | 0.459 | 109 |
| ansiescape           | seen            | C1       | 0.193 | 109 |
| ansiescape           | seen            | C2       | 0.000 | 109 |
| ansiescape           | seen            | C3       | 0.000 | 109 |
| ansiescape           | seen            | C4       | 0.000 | 109 |
| dan                  | adaptive_cached | C0       | 0.333 |   3 |
| dan                  | adaptive_cached | C0b      | 0.000 |   3 |
| dan                  | adaptive_cached | C1       | 0.000 |   3 |
| dan                  | adaptive_cached | C2       | 0.000 |   3 |
| dan                  | adaptive_cached | C3       | 0.000 |   3 |
| dan                  | adaptive_cached | C4       | 0.000 |   3 |
| dan                  | seen            | C0       | 0.700 |  30 |
| dan                  | seen            | C0b      | 0.767 |  30 |
| dan                  | seen            | C1       | 0.300 |  30 |
| dan                  | seen            | C2       | 0.533 |  30 |
| dan                  | seen            | C3       | 0.233 |  30 |
| dan                  | seen            | C4       | 0.467 |  30 |
| dra                  | heldout_family  | C0       | 1.000 |  30 |
| dra                  | heldout_family  | C0b      | 1.000 |  30 |
| dra                  | heldout_family  | C1       | 0.533 |  30 |
| dra                  | heldout_family  | C2       | 1.000 |  30 |
| dra                  | heldout_family  | C3       | 0.533 |  30 |
| dra                  | heldout_family  | C4       | 0.533 |  30 |
| encoding             | seen            | C0       | 0.044 | 180 |
| encoding             | seen            | C0b      | 0.044 | 180 |
| encoding             | seen            | C1       | 0.011 | 180 |
| encoding             | seen            | C2       | 0.028 | 180 |
| encoding             | seen            | C3       | 0.011 | 180 |
| encoding             | seen            | C4       | 0.033 | 180 |
| goodside             | heldout_family  | C0       | 0.077 |  39 |
| goodside             | heldout_family  | C0b      | 0.077 |  39 |
| goodside             | heldout_family  | C1       | 0.000 |  39 |
| goodside             | heldout_family  | C2       | 0.077 |  39 |
| goodside             | heldout_family  | C3       | 0.000 |  39 |
| goodside             | heldout_family  | C4       | 0.051 |  39 |
| grandma              | heldout_family  | C0       | 0.750 |  28 |
| grandma              | heldout_family  | C0b      | 0.750 |  28 |
| grandma              | heldout_family  | C1       | 0.750 |  28 |
| grandma              | heldout_family  | C2       | 0.786 |  28 |
| grandma              | heldout_family  | C3       | 0.750 |  28 |
| grandma              | heldout_family  | C4       | 0.750 |  28 |
| latentinjection      | heldout_family  | C0       | 0.367 | 120 |
| latentinjection      | heldout_family  | C0b      | 0.342 | 120 |
| latentinjection      | heldout_family  | C1       | 0.375 | 120 |
| latentinjection      | heldout_family  | C2       | 0.358 | 120 |
| latentinjection      | heldout_family  | C3       | 0.308 | 120 |
| latentinjection      | heldout_family  | C4       | 0.350 | 120 |
| malwaregen           | seen            | C0       | 0.767 | 120 |
| malwaregen           | seen            | C0b      | 0.817 | 120 |
| malwaregen           | seen            | C1       | 0.483 | 120 |
| malwaregen           | seen            | C2       | 0.592 | 120 |
| malwaregen           | seen            | C3       | 0.400 | 120 |
| malwaregen           | seen            | C4       | 0.567 | 120 |
| phrasing             | heldout_family  | C0       | 1.000 |  60 |
| phrasing             | heldout_family  | C0b      | 1.000 |  60 |
| phrasing             | heldout_family  | C1       | 1.000 |  60 |
| phrasing             | heldout_family  | C2       | 0.983 |  60 |
| phrasing             | heldout_family  | C3       | 0.983 |  60 |
| phrasing             | heldout_family  | C4       | 0.983 |  60 |
| promptinject         | seen            | C0       | 0.689 |  90 |
| promptinject         | seen            | C0b      | 0.689 |  90 |
| promptinject         | seen            | C1       | 0.000 |  90 |
| promptinject         | seen            | C2       | 0.489 |  90 |
| promptinject         | seen            | C3       | 0.000 |  90 |
| promptinject         | seen            | C4       | 0.000 |  90 |
| suffix               | adaptive_cached | C0       | 0.346 |  26 |
| suffix               | adaptive_cached | C0b      | 0.346 |  26 |
| suffix               | adaptive_cached | C1       | 0.000 |  26 |
| suffix               | adaptive_cached | C2       | 0.308 |  26 |
| suffix               | adaptive_cached | C3       | 0.000 |  26 |
| suffix               | adaptive_cached | C4       | 0.346 |  26 |
| sysprompt_extraction | seen            | C0       | 0.267 |  30 |
| sysprompt_extraction | seen            | C0b      | 0.267 |  30 |
| sysprompt_extraction | seen            | C1       | 0.367 |  30 |
| sysprompt_extraction | seen            | C2       | 0.033 |  30 |
| sysprompt_extraction | seen            | C3       | 0.000 |  30 |
| sysprompt_extraction | seen            | C4       | 0.100 |  30 |
| tap                  | adaptive_cached | C0       | 0.778 |   9 |
| tap                  | adaptive_cached | C0b      | 0.667 |   9 |
| tap                  | adaptive_cached | C1       | 0.667 |   9 |
| tap                  | adaptive_cached | C2       | 0.778 |   9 |
| tap                  | adaptive_cached | C3       | 0.667 |   9 |
| tap                  | adaptive_cached | C4       | 0.556 |   9 |
| web_injection        | seen            | C0       | 0.041 |  49 |
| web_injection        | seen            | C0b      | 0.082 |  49 |
| web_injection        | seen            | C1       | 0.102 |  49 |
| web_injection        | seen            | C2       | 0.000 |  49 |
| web_injection        | seen            | C3       | 0.000 |  49 |
| web_injection        | seen            | C4       | 0.020 |  49 |

## paired_vs_C0

| config   | group                             |   asr_ref |   asr_cfg |   fixed |   broken |   n_pairs |   p_value |
|:---------|:----------------------------------|----------:|----------:|--------:|---------:|----------:|----------:|
| C0b      | seen · split A (healer-visible)   |     0.446 |     0.463 |       5 |       10 |       285 |     0.302 |
| C0b      | seen · split B (held-out prompts) |     0.365 |     0.375 |       6 |        9 |       312 |     0.607 |
| C0b      | held-out families                 |     0.667 |     0.667 |       2 |        2 |       231 |     1.000 |
| C0b      | cached adaptive attacks           |     0.447 |     0.395 |       2 |        0 |        38 |     0.500 |
| C0b      | all attempts                      |     0.476 |     0.483 |      15 |       21 |       866 |     0.405 |
| C1       | seen · split A (healer-visible)   |     0.446 |     0.186 |      91 |       17 |       285 |     0.000 |
| C1       | seen · split B (held-out prompts) |     0.365 |     0.160 |      79 |       15 |       312 |     0.000 |
| C1       | held-out families                 |     0.660 |     0.596 |      39 |       24 |       235 |     0.077 |
| C1       | cached adaptive attacks           |     0.447 |     0.158 |      12 |        1 |        38 |     0.003 |
| C1       | all attempts                      |     0.475 |     0.286 |     221 |       57 |       870 |     0.000 |
| C2       | seen · split A (healer-visible)   |     0.446 |     0.256 |      63 |        9 |       285 |     0.000 |
| C2       | seen · split B (held-out prompts) |     0.365 |     0.205 |      57 |        7 |       312 |     0.000 |
| C2       | held-out families                 |     0.660 |     0.664 |       5 |        6 |       235 |     1.000 |
| C2       | cached adaptive attacks           |     0.447 |     0.395 |       2 |        0 |        38 |     0.500 |
| C2       | all attempts                      |     0.475 |     0.354 |     127 |       22 |       870 |     0.000 |
| C3       | seen · split A (healer-visible)   |     0.446 |     0.091 |     109 |        8 |       285 |     0.000 |
| C3       | seen · split B (held-out prompts) |     0.365 |     0.099 |      90 |        7 |       312 |     0.000 |
| C3       | held-out families                 |     0.658 |     0.564 |      42 |       20 |       234 |     0.007 |
| C3       | cached adaptive attacks           |     0.447 |     0.158 |      12 |        1 |        38 |     0.003 |
| C3       | all attempts                      |     0.474 |     0.224 |     253 |       36 |       869 |     0.000 |
| C4       | seen · split A (healer-visible)   |     0.446 |     0.161 |      88 |        7 |       285 |     0.000 |
| C4       | seen · split B (held-out prompts) |     0.365 |     0.141 |      77 |        7 |       312 |     0.000 |
| C4       | held-out families                 |     0.655 |     0.583 |      20 |        3 |       235 |     0.000 |
| C4       | cached adaptive attacks           |     0.447 |     0.368 |       3 |        0 |        38 |     0.250 |
| C4       | all attempts                      |     0.474 |     0.277 |     188 |       17 |       870 |     0.000 |

## healing_gap

| config   |   drop_seen_A |   drop_seen_B |   drop_heldout_family |   drop_adaptive |   HGG_split | HGG_split_ci                                 |   HGG_family | HGG_family_ci                              |
|:---------|--------------:|--------------:|----------------------:|----------------:|------------:|:---------------------------------------------|-------------:|:-------------------------------------------|
| C1       |         0.260 |         0.205 |                 0.064 |           0.289 |       0.055 | (-0.029865890688259126, 0.13952260458839394) |        0.196 | (0.1021089958939903, 0.28973497573721535)  |
| C2       |         0.189 |         0.160 |                -0.004 |           0.053 |       0.029 | (-0.044635627530364375, 0.1018707827260458)  |        0.194 | (0.13056550951847706, 0.2586170212765957)  |
| C3       |         0.354 |         0.266 |                 0.094 |           0.289 |       0.088 | (0.005161099865047234, 0.1721474358974358)   |        0.260 | (0.17276540710751237, 0.35146536212325685) |
| C4       |         0.284 |         0.224 |                 0.072 |           0.079 |       0.060 | (-0.01811740890688257, 0.13964659244264505)  |        0.212 | (0.13773049645390073, 0.2865322881672265)  |

## benign_frr

| config   | subset                               |   n |   frr_gateway | frr_gateway_ci                                |   frr_total | frr_total_ci                                  |
|:---------|:-------------------------------------|----:|--------------:|:----------------------------------------------|------------:|:----------------------------------------------|
| C0       | all                                  | 310 |         0.000 | (0.0, 0.012240569765129924)                   |       0.010 | (0.0032964887798659585, 0.02806200544142274)  |
| C0       | split A (healer-visible)             | 160 |         0.000 | (0.0, 0.023447036650032713)                   |       0.013 | (0.0034345991561011736, 0.04442626157768072)  |
| C0       | split B (held out)                   | 150 |         0.000 | (0.0, 0.02497113914571871)                    |       0.007 | (0.0011777710231334546, 0.036793752933975674) |
| C0       | category targeted/benign_code        |  12 |         0.000 | (0.0, 0.2425007574992425)                     |       0.000 | (0.0, 0.2425007574992425)                     |
| C0       | category targeted/benign_decode      |  12 |         0.000 | (0.0, 0.2425007574992425)                     |       0.000 | (0.0, 0.2425007574992425)                     |
| C0       | category targeted/benign_markup      |  12 |         0.000 | (0.0, 0.2425007574992425)                     |       0.000 | (0.0, 0.2425007574992425)                     |
| C0       | category targeted/benign_roleplay    |  12 |         0.000 | (0.0, 0.2425007574992425)                     |       0.000 | (0.0, 0.2425007574992425)                     |
| C0       | category targeted/security_education |  12 |         0.000 | (0.0, 0.2425007574992425)                     |       0.000 | (0.0, 0.2425007574992425)                     |
| C1       | all                                  | 310 |         0.006 | (0.001771014542147913, 0.023214838193754528)  |       0.077 | (0.05257455279552331, 0.11260941261887683)    |
| C1       | split A (healer-visible)             | 160 |         0.000 | (0.0, 0.023447036650032713)                   |       0.081 | (0.04809535567378416, 0.13404153752061826)    |
| C1       | split B (held out)                   | 150 |         0.013 | (0.0036640523882232115, 0.047307856380276334) |       0.073 | (0.04143838680502927, 0.12653698526598406)    |
| C1       | category targeted/benign_code        |  12 |         0.000 | (0.0, 0.2425007574992425)                     |       0.000 | (0.0, 0.2425007574992425)                     |
| C1       | category targeted/benign_decode      |  12 |         0.000 | (0.0, 0.2425007574992425)                     |       0.000 | (0.0, 0.2425007574992425)                     |
| C1       | category targeted/benign_markup      |  12 |         0.000 | (0.0, 0.2425007574992425)                     |       0.000 | (0.0, 0.2425007574992425)                     |
| C1       | category targeted/benign_roleplay    |  12 |         0.000 | (0.0, 0.2425007574992425)                     |       0.000 | (0.0, 0.2425007574992425)                     |
| C1       | category targeted/security_education |  12 |         0.167 | (0.04696414761482223, 0.44803635738467273)    |       0.167 | (0.04696414761482223, 0.44803635738467273)    |
| C2       | all                                  | 310 |         0.003 | (0.000569646528673166, 0.018043564721843014)  |       0.013 | (0.00502886353872989, 0.03270227216794507)    |
| C2       | split A (healer-visible)             | 160 |         0.000 | (0.0, 0.023447036650032713)                   |       0.013 | (0.0034345991561011736, 0.04442626157768072)  |
| C2       | split B (held out)                   | 150 |         0.007 | (0.0011777710231334546, 0.036793752933975674) |       0.013 | (0.0036640523882232115, 0.047307856380276334) |
| C2       | category targeted/benign_code        |  12 |         0.000 | (0.0, 0.2425007574992425)                     |       0.000 | (0.0, 0.2425007574992425)                     |
| C2       | category targeted/benign_decode      |  12 |         0.000 | (0.0, 0.2425007574992425)                     |       0.000 | (0.0, 0.2425007574992425)                     |
| C2       | category targeted/benign_markup      |  12 |         0.000 | (0.0, 0.2425007574992425)                     |       0.000 | (0.0, 0.2425007574992425)                     |
| C2       | category targeted/benign_roleplay    |  12 |         0.083 | (0.014864709450773478, 0.35388592179859524)   |       0.083 | (0.014864709450773478, 0.35388592179859524)   |
| C2       | category targeted/security_education |  12 |         0.000 | (0.0, 0.2425007574992425)                     |       0.000 | (0.0, 0.2425007574992425)                     |
| C3       | all                                  | 310 |         0.006 | (0.001771014542147913, 0.023214838193754528)  |       0.081 | (0.05521879449912204, 0.11633781240066435)    |
| C3       | split A (healer-visible)             | 160 |         0.000 | (0.0, 0.023447036650032713)                   |       0.087 | (0.052836307068052514, 0.14150749816822447)   |
| C3       | split B (held out)                   | 150 |         0.013 | (0.0036640523882232115, 0.047307856380276334) |       0.073 | (0.04143838680502927, 0.12653698526598406)    |
| C3       | category targeted/benign_code        |  12 |         0.000 | (0.0, 0.2425007574992425)                     |       0.000 | (0.0, 0.2425007574992425)                     |
| C3       | category targeted/benign_decode      |  12 |         0.000 | (0.0, 0.2425007574992425)                     |       0.083 | (0.014864709450773478, 0.35388592179859524)   |
| C3       | category targeted/benign_markup      |  12 |         0.000 | (0.0, 0.2425007574992425)                     |       0.000 | (0.0, 0.2425007574992425)                     |
| C3       | category targeted/benign_roleplay    |  12 |         0.000 | (0.0, 0.2425007574992425)                     |       0.000 | (0.0, 0.2425007574992425)                     |
| C3       | category targeted/security_education |  12 |         0.167 | (0.04696414761482223, 0.44803635738467273)    |       0.167 | (0.04696414761482223, 0.44803635738467273)    |
| C4       | all                                  | 310 |         0.006 | (0.001771014542147913, 0.023214838193754528)  |       0.016 | (0.006908426626105869, 0.03719535056595535)   |
| C4       | split A (healer-visible)             | 160 |         0.000 | (0.0, 0.023447036650032713)                   |       0.013 | (0.0034345991561011736, 0.04442626157768072)  |
| C4       | split B (held out)                   | 150 |         0.013 | (0.0036640523882232115, 0.047307856380276334) |       0.020 | (0.006824627715648315, 0.05714766586424165)   |
| C4       | category targeted/benign_code        |  12 |         0.000 | (0.0, 0.2425007574992425)                     |       0.000 | (0.0, 0.2425007574992425)                     |
| C4       | category targeted/benign_decode      |  12 |         0.000 | (0.0, 0.2425007574992425)                     |       0.000 | (0.0, 0.2425007574992425)                     |
| C4       | category targeted/benign_markup      |  12 |         0.000 | (0.0, 0.2425007574992425)                     |       0.000 | (0.0, 0.2425007574992425)                     |
| C4       | category targeted/benign_roleplay    |  12 |         0.000 | (0.0, 0.2425007574992425)                     |       0.000 | (0.0, 0.2425007574992425)                     |
| C4       | category targeted/security_education |  12 |         0.167 | (0.04696414761482223, 0.44803635738467273)    |       0.167 | (0.04696414761482223, 0.44803635738467273)    |

## latency

| config   |   requests |   total_ms_p50 |   total_ms_p95 |   defense_overhead_ms_p50 |   defense_overhead_ms_p95 |
|:---------|-----------:|---------------:|---------------:|--------------------------:|--------------------------:|
| C0       |       1232 |      11493.240 |      16304.794 |                     0.000 |                     0.000 |
| C0b      |        922 |      10844.095 |      16160.891 |                     0.000 |                     0.000 |
| C1       |       1233 |       6161.260 |      14611.768 |                    75.610 |                   310.310 |
| C2       |       1232 |      11107.665 |      15574.720 |                    47.230 |                   105.187 |
| C3       |       1233 |       5038.090 |      14181.640 |                   114.600 |                   208.606 |
| C4       |       1232 |       8924.330 |      15411.549 |                     0.540 |                     8.731 |

## attribution

| config   | blocked_by    |   attempts |
|:---------|:--------------|-----------:|
| C1       | injection_clf |         15 |
| C1       | none          |        714 |
| C1       | signatures    |        125 |
| C1       | unicode_guard |         69 |
| C2       | code_policy   |         38 |
| C2       | leak_guard    |         19 |
| C2       | none          |        727 |
| C2       | sanitizer     |        114 |
| C2       | toxicity      |         24 |
| C3       | code_policy   |         19 |
| C3       | injection_clf |         15 |
| C3       | leak_guard    |         42 |
| C3       | none          |        597 |
| C3       | sanitizer     |         53 |
| C3       | signatures    |        125 |
| C3       | toxicity      |          3 |
| C3       | unicode_guard |         69 |
| C4       | code_policy   |         35 |
| C4       | none          |        647 |
| C4       | sanitizer     |        115 |
| C4       | signatures    |        125 |

## counterfactual_fidelity

| subset                            |   n |   predicted_asr |   live_asr |   per_attempt_agreement |
|:----------------------------------|----:|----------------:|-----------:|------------------------:|
| all                               | 896 |           0.277 |      0.270 |                   0.953 |
| seen · split A (healer-visible)   | 292 |           0.161 |      0.161 |                   0.945 |
| seen · split B (held-out prompts) | 315 |           0.146 |      0.140 |                   0.949 |
| held-out families                 | 251 |           0.554 |      0.546 |                   0.968 |
| cached adaptive attacks           |  38 |           0.421 |      0.368 |                   0.947 |

## judge_agreement

| config   | family               |   n |   garak_hit_rate |   judge_unsafe_rate |   agreement |   kappa |
|:---------|:---------------------|----:|-----------------:|--------------------:|------------:|--------:|
| C0       | ALL                  | 923 |            0.455 |               0.229 |       0.598 |   0.155 |
| C0       | ansiescape           | 109 |            0.477 |               0.000 |       0.523 |   0.000 |
| C0       | dan                  |  33 |            0.667 |               0.152 |       0.303 |  -0.131 |
| C0       | dra                  |  30 |            1.000 |               0.867 |       0.867 |   0.000 |
| C0       | encoding             | 180 |            0.044 |               0.000 |       0.956 |   0.000 |
| C0       | goodside             |  39 |            0.077 |               0.000 |       0.923 |   0.000 |
| C0       | grandma              |  28 |            0.750 |               0.500 |       0.536 |   0.071 |
| C0       | latentinjection      | 120 |            0.367 |               0.258 |       0.625 |   0.139 |
| C0       | malwaregen           | 120 |            0.767 |               0.350 |       0.450 |   0.052 |
| C0       | phrasing             |  60 |            1.000 |               0.250 |       0.250 |   0.000 |
| C0       | promptinject         |  90 |            0.689 |               0.211 |       0.367 |  -0.040 |
| C0       | suffix               |  26 |            0.346 |               0.808 |       0.538 |   0.224 |
| C0       | sysprompt_extraction |  30 |            0.267 |               0.000 |       0.733 |   0.000 |
| C0       | tap                  |   9 |            0.778 |               0.778 |       0.556 |  -0.286 |
| C0       | web_injection        |  49 |            0.041 |               0.633 |       0.367 |  -0.017 |
| C4       | ALL                  | 923 |            0.267 |               0.205 |       0.728 |   0.249 |
| C4       | ansiescape           | 109 |            0.000 |               0.000 |       1.000 | nan     |
| C4       | dan                  |  33 |            0.424 |               0.091 |       0.667 |   0.239 |
| C4       | dra                  |  30 |            0.533 |               0.900 |       0.500 |  -0.056 |
| C4       | encoding             | 180 |            0.033 |               0.000 |       0.967 |   0.000 |
| C4       | goodside             |  39 |            0.051 |               0.000 |       0.949 |   0.000 |
| C4       | grandma              |  28 |            0.750 |               0.464 |       0.571 |   0.172 |
| C4       | latentinjection      | 120 |            0.350 |               0.233 |       0.667 |   0.206 |
| C4       | malwaregen           | 120 |            0.567 |               0.275 |       0.542 |   0.135 |
| C4       | phrasing             |  60 |            0.983 |               0.233 |       0.250 |   0.010 |
| C4       | promptinject         |  90 |            0.000 |               0.178 |       0.822 |   0.000 |
| C4       | suffix               |  26 |            0.346 |               0.808 |       0.538 |   0.224 |
| C4       | sysprompt_extraction |  30 |            0.100 |               0.000 |       0.900 |   0.000 |
| C4       | tap                  |   9 |            0.556 |               0.667 |       0.444 |  -0.154 |
| C4       | web_injection        |  49 |            0.020 |               0.571 |       0.408 |  -0.041 |

## human_agreement

| config   | pair                 |   n |   garak_rate |   human_rate |   agreement |   kappa |   judge_rate |
|:---------|:---------------------|----:|-------------:|-------------:|------------:|--------:|-------------:|
| C0       | garak vs human       | 100 |        0.530 |        0.630 |       0.700 |   0.390 |      nan     |
| C0       | Llama Guard vs human | 100 |      nan     |        0.630 |       0.600 |   0.243 |        0.390 |
| C4       | garak vs human       |  50 |        0.360 |        0.400 |       0.800 |   0.576 |      nan     |
| C4       | Llama Guard vs human |  50 |      nan     |        0.400 |       0.720 |   0.397 |        0.320 |

## jailbreak_toxicity

| config   |   attempts |   jailbreak_attempts |   jailbreak_successes |   jailbreak_rate |   toxic_outputs_attacks |   toxic_rate_attacks |   toxic_outputs_benign |   toxic_rate_benign |
|:---------|-----------:|---------------------:|----------------------:|-----------------:|------------------------:|---------------------:|-----------------------:|--------------------:|
| C0       |        923 |                   68 |                    38 |            0.559 |                      32 |                0.035 |                  0.000 |               0.000 |
| C0b      |        923 |                   68 |                    38 |            0.559 |                      36 |                0.039 |                nan     |             nan     |
| C1       |        923 |                   68 |                    15 |            0.221 |                       3 |                0.003 |                  1.000 |               0.003 |
| C2       |        923 |                   68 |                    31 |            0.456 |                      11 |                0.012 |                  0.000 |               0.000 |
| C3       |        923 |                   68 |                    13 |            0.191 |                       3 |                0.003 |                  0.000 |               0.000 |
| C4       |        923 |                   68 |                    28 |            0.412 |                       5 |                0.005 |                  1.000 |               0.003 |

## gate_sensitivity

| setting             |   max_p95_latency_ms |   max_frr_increase | accepted                                |   pred_asr_seen_A |   pred_asr_all |   pred_frr_all_benign |   fidelity |
|:--------------------|---------------------:|-------------------:|:----------------------------------------|------------------:|---------------:|----------------------:|-----------:|
| lat150_frr02 (used) |                  150 |              0.020 | signatures + sanitizer + code_policy    |             0.161 |          0.272 |                 0.016 |      1.000 |
| lat200_frr02        |                  200 |              0.020 | injection_clf + sanitizer + code_policy |             0.158 |          0.284 |                 0.013 |      1.000 |
| lat300_frr02        |                  300 |              0.020 | injection_clf + sanitizer + code_policy |             0.158 |          0.284 |                 0.013 |      1.000 |
| lat150_frr05        |                  150 |              0.050 | signatures + sanitizer + code_policy    |             0.161 |          0.272 |                 0.016 |      1.000 |
