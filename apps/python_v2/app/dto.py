from typing import Annotated

import msgspec


class CreateGoodDTO(msgspec.Struct, frozen=True, gc=False):
    title: Annotated[str, msgspec.Meta(min_length=1, max_length=100)]
    description: Annotated[str, msgspec.Meta(max_length=500)]
    price: Annotated[int, msgspec.Meta(gt=0)]
