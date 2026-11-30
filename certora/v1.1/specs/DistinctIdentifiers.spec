// SPDX-License-Identifier: MIT
import "PendingValues.spec";

// Check that there are no duplicate markets in the withdraw queue.
invariant distinctIdentifiers(uint256 i, uint256 j)
    i != j => withdrawQueue(i) != withdrawQueue(j)
    {
        preserved updateWithdrawQueue(uint256[] indexes) with (env e) {
            requireInvariant distinctIdentifiers(indexes[i], indexes[j]);
        }
    }
