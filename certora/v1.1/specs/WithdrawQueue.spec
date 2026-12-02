// SPDX-License-Identifier: GPL-2.0-or-later

persistent ghost mapping(MetaMorphoHarness.Id => uint256) withdrawRank {
    init_state axiom forall MetaMorphoHarness.Id id. withdrawRank[id] == 0;
}

persistent ghost mapping(MetaMorphoHarness.Id => uint256) deletedAt {
    init_state axiom forall MetaMorphoHarness.Id id. deletedAt[id] == 0;
}

persistent ghost uint256 lastIndexWithdraw {
    init_state axiom lastIndexWithdraw == 0;
}

hook Sstore currentContract.withdrawQueue.length uint256 length (uint256 oldLength) {
    if (length < oldLength) {
        havoc withdrawRank assuming forall MetaMorphoHarness.Id id. withdrawRank@new[id] == (withdrawRank@old[id] > length ? 0 : withdrawRank@old[id]);
    }
}

hook Sload MetaMorphoHarness.Id id withdrawQueue[INDEX uint256 i] {
    lastIndexWithdraw = i;
}

hook Sstore withdrawQueue[INDEX uint256 i] MetaMorphoHarness.Id newId (MetaMorphoHarness.Id oldId) {
    if (i < currentContract.withdrawQueue.length) {
        if (withdrawRank[oldId] == i + 1) {
            withdrawRank[oldId] = 0;
        }
        withdrawRank[newId] = assert_uint256(i + 1);
    }
}

// During updateWithdrawQueue, cap stores only occur when deleting config.
// Other zero-cap stores are harmless: deletedAt is only read after that method.
hook Sstore config[KEY MetaMorphoHarness.Id id].cap uint184 cap {
    if (cap == 0) {
        deletedAt[id] = lastIndexWithdraw;
    }
}
