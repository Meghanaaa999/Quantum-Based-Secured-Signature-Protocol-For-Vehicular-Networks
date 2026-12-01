"""Quantum aggregate signature scheme for VANETs (paper Sections 4-5)."""

from crypto.keys import KeyPair, PublicKey, keygen, quantum_one_way_f
from crypto.signature import (
    AggregateSignature,
    ReferenceStore,
    SignaturePart,
    aggregate,
    make_entangled_halves,
    msg_to_bits,
    sign,
    verify,
    verify_one,
)
from crypto.pseudonym import PseudonymAuthority

__all__ = [
    "KeyPair", "PublicKey", "keygen", "quantum_one_way_f",
    "AggregateSignature", "ReferenceStore", "SignaturePart",
    "aggregate", "make_entangled_halves", "msg_to_bits", "sign",
    "verify", "verify_one", "PseudonymAuthority",
]
