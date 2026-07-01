import hashlib
import json
from datetime import datetime


class Block:
    def __init__(
        self,
        index,
        timestamp,
        product_id,
        stage,
        location,
        temperature,
        handler,
        previous_hash,
    ):
        self.index = index
        self.timestamp = timestamp
        self.product_id = product_id
        self.stage = stage
        self.location = location
        self.temperature = temperature
        self.handler = handler
        self.previous_hash = previous_hash
        self.hash = self.calculate_hash()

    def calculate_hash(self):
        block_data = {
            "index": self.index,
            "timestamp": self.timestamp,
            "product_id": self.product_id,
            "stage": self.stage,
            "location": self.location,
            "temperature": self.temperature,
            "handler": self.handler,
            "previous_hash": self.previous_hash,
        }
        block_string = json.dumps(block_data, sort_keys=True)
        return hashlib.sha256(block_string.encode()).hexdigest()


class Blockchain:
    def __init__(self):
        self.chain = [self.create_genesis_block()]

    def create_genesis_block(self):
        return Block(
            index=0,
            timestamp=datetime.now().isoformat(),
            product_id="GENESIS",
            stage="Genesis Block",
            location="System",
            temperature=None,
            handler="System",
            previous_hash="0",
        )

    def add_block(self, product_id, stage, location, temperature, handler):
        previous_block = self.chain[-1]
        new_block = Block(
            index=len(self.chain),
            timestamp=datetime.now().isoformat(),
            product_id=product_id,
            stage=stage,
            location=location,
            temperature=temperature,
            handler=handler,
            previous_hash=previous_block.hash,
        )
        self.chain.append(new_block)
        return new_block

    def calculate_hash(self, block):
        return block.calculate_hash()

    def is_chain_valid(self):
        for i in range(1, len(self.chain)):
            current_block = self.chain[i]
            previous_block = self.chain[i - 1]

            if current_block.hash != current_block.calculate_hash():
                return False

            if current_block.previous_hash != previous_block.hash:
                return False

        return True
