# SMS spam classifier

Source: [UCI SMS Spam Collection](https://archive.ics.uci.edu/dataset/228/sms+spam+collection), Almeida and Hidalgo. Lowercased duplicate messages removed before a stratified 80/20 split (seed 42).

Training examples: 4127. Held-out examples: 1032. Spam precision 0.909, recall 0.938, F1 0.923. Confusion matrix (rows actual, columns predicted, ham then spam): [[892, 12], [8, 120]]. These metrics describe English SMS, not deployment chat traffic.
