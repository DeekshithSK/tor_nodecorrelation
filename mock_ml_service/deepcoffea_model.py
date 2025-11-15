"""Minimal DeepCoFFEA-style model definition used by the mock ML service."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List, Sequence

import torch
from torch import nn


@dataclass
class DeepCoFFEAConfig:
    """Configuration describing the encoder and classifier architecture."""

    input_dim: int
    fe_layers: Sequence[int]
    classifier_layers: Sequence[int]


def _ensure_layer_sizes(sizes: Sequence[int]) -> List[int]:
    return [int(dim) for dim in sizes]


def _build_mlp(layers: Sequence[int], *, final_sigmoid: bool = False) -> nn.Sequential:
    modules: List[nn.Module] = []
    for in_dim, out_dim in zip(layers[:-1], layers[1:]):
        modules.append(nn.Linear(in_dim, out_dim))
        if out_dim != layers[-1]:
            modules.append(nn.ReLU())
    if final_sigmoid:
        modules.append(nn.Sigmoid())
    return nn.Sequential(*modules)


class DeepCoFFEACorrelationModel(nn.Module):
    """
    Feed-forward network that encodes entry/exit flows and produces a similarity score.
    """

    def __init__(self, config: DeepCoFFEAConfig | dict):
        super().__init__()
        if isinstance(config, dict):
            config = DeepCoFFEAConfig(
                input_dim=int(config.get("input_dim", 3000)),
                fe_layers=_ensure_layer_sizes(
                    config.get("fe_layers") or [3000, 1024, 256]
                ),
                classifier_layers=_ensure_layer_sizes(
                    config.get("classifier_layers") or [512, 128, 1]
                ),
            )

        self.input_dim = int(config.input_dim)
        self.feature_len = self.input_dim
        self.embedding_dim = int(config.fe_layers[-1]) if config.fe_layers else 256

        fe_layers = list(config.fe_layers)
        if fe_layers[0] != self.input_dim:
            fe_layers.insert(0, self.input_dim)

        classifier_layers = list(config.classifier_layers)
        expected_classifier_input = self.embedding_dim * 2
        if classifier_layers[0] != expected_classifier_input:
            classifier_layers.insert(0, expected_classifier_input)

        self.fe = nn.Sequential()
        fe_modules: List[nn.Module] = []
        for in_dim, out_dim in zip(fe_layers[:-1], fe_layers[1:]):
            fe_modules.append(nn.Linear(in_dim, out_dim))
            fe_modules.append(nn.ReLU())
        self.fe = nn.Sequential(*fe_modules)

        classifier_modules: List[nn.Module] = []
        for idx, (in_dim, out_dim) in enumerate(
            zip(classifier_layers[:-1], classifier_layers[1:])
        ):
            classifier_modules.append(nn.Linear(in_dim, out_dim))
            if idx < len(classifier_layers) - 2:
                classifier_modules.append(nn.ReLU())
        classifier_modules.append(nn.Sigmoid())
        self.classifier = nn.Sequential(*classifier_modules)

    def forward(self, entry_features: torch.Tensor, exit_features: torch.Tensor) -> torch.Tensor:
        if entry_features.dim() == 1:
            entry_features = entry_features.unsqueeze(0)
        if exit_features.dim() == 1:
            exit_features = exit_features.unsqueeze(0)

        entry_emb = self.fe(entry_features)
        exit_emb = self.fe(exit_features)
        combined = torch.cat([entry_emb, exit_emb], dim=1)
        return self.classifier(combined)

