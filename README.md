# Morpho Vault V1 (MetaMorpho)

> [!NOTE]
> The latest version of Morpho Vault is [Morpho Vault V2](https://github.com/morpho-org/vault-v2).

## Overview

This repository contains MetaMorpho [V1.0](./src/v1.0/MetaMorpho.sol), [V1.1](./src/v1.1/MetaMorphoV1_1.sol), and the [Public Allocator](./src/periphery/public-allocator/).
See [V1.1 differences](#v11-differences) for the version-specific behavior.
The contracts, tests, and Certora verification of each version live in `src/<version>`, `test/<version>`, and `certora/<version>`, respectively.

MetaMorpho is a protocol for non-custodial risk management on top of [Morpho Blue](https://github.com/morpho-org/morpho-blue).
It enables anyone to create a vault depositing liquidity into multiple Morpho Blue markets.
It offers a seamless experience similar to Aave and Compound.

Users of MetaMorpho are liquidity providers who want to earn from borrowing interest without having to actively manage the risk of their position.
The curation of the deposited assets is handled by a set of different roles (owner, curator and allocators).
These roles are primarily responsible for adding Morpho Blue markets to or removing them from the vault's `withdrawQueue` and allocating the vault's assets across those markets.

[`MetaMorpho`](./src/v1.0/MetaMorpho.sol) and [`MetaMorphoV1_1`](./src/v1.1/MetaMorphoV1_1.sol) vaults are [ERC-4626](https://eips.ethereum.org/EIPS/eip-4626) vaults, with ([ERC-2612](https://eips.ethereum.org/EIPS/eip-2612)) permit.
One MetaMorpho vault is related to one loan asset on Morpho Blue.
The [`MetaMorphoFactory`](./src/v1.0/MetaMorphoFactory.sol) (V1.0) and [`MetaMorphoV1_1Factory`](./src/v1.1/MetaMorphoV1_1Factory.sol) (V1.1) deploy immutable onchain instances of MetaMorpho vaults.

The [Public Allocator](./src/periphery/public-allocator/) lets anyone reallocate liquidity within limits set by vault owners.

Users can supply or withdraw assets at any time, depending on the available liquidity on Morpho Blue.
A MetaMorpho vault can have at most 30 markets in its `withdrawQueue`.
Each market has a supply cap that guarantees that allocators cannot reallocate more than that limit to that market.
The vault can have more exposure to a given market than its supply cap because of donations or because of interests.
By default, the supply cap of a market is set to 0.

There are 4 different roles for a MetaMorpho vault: owner, curator, guardian & allocator.

The vault owner can set a performance fee, cutting up to 50% of the generated interest.
The `feeRecipient` can then withdraw the accumulated fee at any time.

The vault may be entitled to some rewards emitted on Morpho Blue markets the vault has supplied to.
Those rewards can be transferred to the `skimRecipient`.
The vault's owner has the choice to distribute back these rewards to vault depositors however they want.
For more information about this use case, see the [Rewards](#rewards) section.

All actions that may be against users' interests (e.g. adding a market with a high supply cap to the `withdrawQueue`) are subject to a timelock.
The timelock must be between 24 hours and 2 weeks, except that V1.1 allows an initial timelock of 0 to simplify vault setup.
Any subsequent timelock change must be between 24 hours and 2 weeks.
The `owner`, or the `guardian` if set, can revoke the action during the timelock.
After the timelock, the action can be executed by anyone.

### V1.1 differences

V1.1 differs from V1.0 in four ways:

- It does not realize bad debt (see the `lostAssets` comments in [documentation](./src/v1.1/interfaces/IMetaMorphoV1_1.sol)).
- The timelock can be set to 0 at deployment.
- The owner can change the vault's name and symbol.
- `reallocate` reverts if any market in the allocation is not in the vault's `withdrawQueue`.

### Roles

#### Owner

Only one address can have this role.

It can:

- Do what the curator can do.
- Do what the guardian can do.
- Transfer or renounce the ownership.
- Set the curator.
- Set allocators.
- Set the rewards recipient.
- Increase the timelock.
- [Timelocked] Decrease the timelock.
- [Timelocked if already set] Set the guardian.
- Set the performance fee (capped at 50%).
- Set the fee recipient.
- [V1.1 only] Set the name and symbol of the vault.

#### Curator

Only one address can have this role.

It can:

- Do what allocators can do.
- Decrease the supply cap of any market.
  - To softly remove a market after the curator has set the supply cap to 0, it is expected from the allocator role to reallocate the supplied liquidity to another market in the `withdrawQueue` with a non-zero cap and then to update the withdraw queue.
- [Timelocked] Increase the supply cap of any market.
- [Timelocked] Submit the forced removal of a market.
  - This action is typically designed to force the removal of a market that keeps reverting thus locking the vault.
  - After the timelock has elapsed, the allocator role can remove the market from the withdraw queue. The vault can no longer withdraw the funds supplied to that market while it is disabled, so they should be considered as lost.
  - If the market functions again, the curator can submit a positive cap and have it accepted after the cap timelock to re-enable the market. The existing position is then accounted for as a donation to the vault (in V1.1, on top of any accrued `lostAssets`).
- Revoke the pending cap of any market.
- Revoke the pending removal of any market.

#### Allocator

Multiple addresses can have this role.

It can:

- Set the `supplyQueue` and `withdrawQueue`, i.e. decide on the order of the markets to supply/withdraw from.
  - Upon a deposit, the vault will supply up to the cap of each Morpho Blue market in the `supplyQueue` in the order set.
  - Upon a withdrawal, the vault will withdraw up to the liquidity of each Morpho Blue market in the `withdrawQueue` in the order set.
  - Only markets with a non-zero cap can be included when setting the `supplyQueue`. The queue can still contain markets whose cap has since dropped to zero; those markets are skipped.
  - The `withdrawQueue` contains exactly the markets that count towards the vault's assets under management (`totalAssets`), without duplicates.
- Instantaneously reallocate assets by supplying to markets with a non-zero cap and withdrawing from markets in the `withdrawQueue`.

> **Warning**
> If `supplyQueue` is empty, depositing to the vault is disabled.

#### Guardian

Only one address can have this role.

It can:

- Revoke the pending timelock.
- Revoke the pending guardian (which means it can revoke any attempt to change the guardian).
- Revoke the pending cap of any market.
- Revoke the pending removal of any market.

### Idle Supply

In some cases, the vault's curator or allocators may want to keep some funds "idle", to guarantee lenders that some liquidity can be withdrawn from the vault (beyond the liquidity of each of the vault's markets).

To achieve this, they can deposit in markets with `address(0)` as the oracle or the collateral, ensuring that these funds can't be borrowed.
They are thus guaranteed to be liquid; though they won't generate interest.
It is advised to use these canonical configurations for "idle" markets:

- `loanToken`: The vault's asset to be able to supply/withdraw funds.
- `collateralToken`: `address(0)` (not necessary since no funds will be borrowed on this market)
- `irm`: `address(0)` (Morpho Blue will skip the call to the IRM in this case, thus reducing the gas cost)
- `oracle`: `address(0)` (not necessary since no funds will be borrowed on this market)
- `lltv`: `0` (not necessary since no funds will be borrowed on this market)

Note that to allocate funds to this idle market, it is first required to enable its cap on MetaMorpho.
Enabling an infinite cap (`type(uint184).max`) will always allow users to deposit on the vault.

### Rewards

To redistribute rewards to vault depositors, it is advised to use the [Universal Rewards Distributor (URD)](https://github.com/morpho-org/universal-rewards-distributor).

Below is a typical example of how this use case would take place:

- If not already done:

  - Create a rewards distributor using the [UrdFactory](https://github.com/morpho-org/universal-rewards-distributor/blob/main/src/UrdFactory.sol) (can be done by anyone).
  - Set the vault’s rewards recipient address to the created URD using `setSkimRecipient`.

- Claim tokens from the Morpho Blue distribution to the vault.

  NB: Anyone can claim tokens on behalf of the vault and automatically transfer them to the vault.
  Thus, this step might be already performed by some third-party.

- Transfer rewards from the vault to the rewards distributor using the `skim` function.

  NB: Anyone can transfer rewards from the vault to the rewards distributor unless it is unset.
  Thus, this step might be already performed by some third-party.
  Note: the amount of rewards transferred corresponds to the vault's balance of reward asset.

- Compute the new root for the vault’s rewards distributor, submit it, wait for the timelock (if any), accept the root, and let vault depositors claim their rewards according to the vault owner’s rewards re-distribution rules.

## Emergency

### A market in the withdraw queue is now considered unsafe

If a market in the `withdrawQueue` is considered unsafe (e.g., risk too high), the curator/owner may want to remove it from the queue in the following way:

- 1. Revoke the pending cap of the market with the `revokePendingCap` function (this can also be done by the guardian).
- 2. Set the cap of the market to 0 with the `submitCap` function.
     To ensure that submit cap does not revert because of a pending cap, it is recommended to batch the two previous transactions, for example using the multicall function of MetaMorpho.
- 3. Withdraw all the supply of this market with the `reallocate` function.
     If there is not enough liquidity on the market, remove the maximum available liquidity with the `reallocate` function, then put the market at the beginning of the withdraw queue (with the `updateWithdrawQueue` function).
- 4. Once all the supply has been removed from the market, the market can be removed from the withdraw queue with the `updateWithdrawQueue` function.

### Market funds are lost

To write off the funds in a faulty market, the curator can force remove that market.
If a market in the `withdrawQueue` starts reverting notably, many of the vault functions would revert as well (because of the call to `totalAssets`).
To turn the vault back to an operating state, the market must be forced removed by the owner/curator, who should follow these steps:

- 1. Revoke the pending cap of the market with the `revokePendingCap` function (this can also be done by the guardian).
- 2. Set the cap of the market to 0 with the `submitCap` function.
     To ensure that submit cap does not revert because of a pending cap, it is recommended to batch the two previous transactions, for example using the multicall function of MetaMorpho.
- 3. Submit a removal of the market with the `submitMarketRemoval` function.
- 4. Wait for the timelock to elapse
- 5. Once the timelock has elapsed, the market can be removed from the withdraw queue with the `updateWithdrawQueue` function.

Warning: Funds in a force-removed market should be considered as lost as described under [Curator](#curator).

### Curator takeover

If the curator starts to submit positive caps for unsafe markets that are not in line with the vault risk parameters, the owner of the vault can:

- 1. Set a new curator with the `setCurator` function.
- 2. Revoke the pending caps submitted by the curator (this can also be done by the guardian or the new curator).
- 3. If the curator had the time to accept a cap (because `timelock` has elapsed before the guardian or the owner had time to act), the owner (or the new curator) must remove the unsafe market from the `withdrawQueue` (see [above](#a-market-in-the-withdraw-queue-is-now-considered-unsafe)).

### Allocator takeover

If one of the allocators starts setting the withdraw queue and/or supply queue that are not in line with the vault risk parameters, or incoherently reallocating assets, the owner of the vault should:

- 1. Deprive the faulty allocator from his privileges with the `setIsAllocator` function.
- 2. Reallocate assets in a way consistent with the vault risk parameters with the `reallocate` function (this can also be done by the curator or the other allocators).
- 3. Set a new withdraw queue that is in line with the vault risk parameters with the `updateWithdrawQueue` function (this can also be done by the curator or the other allocators).
- 4. Set a new supply queue that is in line with the vault risk parameters with the `setSupplyQueue` function (this can also be done by the curator or the other allocators).

## Developers

Compilation, testing and formatting done with `forge`.
Formal verification done with `certora`.

> [!NOTE]
> `MetaMorphoFactory` and `MetaMorphoV1_1Factory` have been deployed on Ethereum and Base with the [metadata hash](https://docs.soliditylang.org/en/latest/metadata.html) included, which appears at two places in the bytecode as they are factories.
> This metadata hash differs from the one of the current sources.

## Audits

All audits are stored in the [audits](./audits/)' folder.

## License

MetaMorpho is licensed under `GPL-2.0-or-later`, see [`LICENSE`](./LICENSE).
Public Allocator source files in [`src/periphery/public-allocator`](./src/periphery/public-allocator/) and tests in [`test/periphery/public-allocator`](./test/periphery/public-allocator/) are licensed under `MIT`, see [`LICENSE-MIT`](./LICENSE-MIT).
