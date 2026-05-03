"""Utility functions for DNA sequence processing."""

# pylint: disable=missing-function-docstring

def clean_sequence(sequence: str) -> str:
    return sequence.upper().replace(" ", "").replace("\n", "").replace("\r", "").strip()


def validate_dna(sequence: str) -> bool:
    if not sequence:
        return False

    allowed = {"A", "T", "G", "C"}
    return all(nucleotide in allowed for nucleotide in sequence)


def get_gc_content(sequence: str) -> float:
    if not sequence:
        return 0.0

    gc_count = sum(1 for nucleotide in sequence if nucleotide in {"G", "C"})
    return round(gc_count / len(sequence) * 100, 2)


def get_complement(sequence: str) -> str:
    complement_map = {
        "A": "T",
        "T": "A",
        "G": "C",
        "C": "G",
    }
    return "".join(complement_map[nucleotide] for nucleotide in sequence)


def get_reverse_complement(sequence: str) -> str:
    return get_complement(sequence)[::-1]


def transcribe_dna_to_rna(sequence: str) -> str:
    return sequence.replace("T", "U")
